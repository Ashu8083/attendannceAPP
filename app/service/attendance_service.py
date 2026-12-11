import asyncio
import uuid
from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.db.UnitOfWork import UnitOfWork
from app.enums.attandance_status import AttendanceStatus, TypeAttendance
from app.enums.employee_status import EmployeeStatus
from app.enums.work_mode import WorkMode
from app.exceptions.custom_exception import (
    AttendanceNotFound,
    EmployeeNotFound,
    EmployeeNotInOfficePremises,
    FaceDoseNotMatch,
    FaceNotFound,
    InvalidLocationCoordinates,
    NotPunchIn,
    OfficeLocationNotConfigured,
    TodayAttendanceAlreadyTaken,
)
from app.face_model.face_embedding import (
    extract_face_embedding_db,
    get_inference_semaphore,
)
from app.face_model.face_matcher import arcface_match
from app.helperFunction.locationcheker import get_distance
from app.models.attendance_record_evidance import AttendanceEvidence
from app.models.attendance_record_model import Attendance
from app.redis_config.redis_config import FaceEmbeddingCache
from app.repo.attendance_evidance_repo import AttendanceEvidenceRepo
from app.repo.attendance_record_repo import AttendanceRepo
from app.repo.employee_face_repo import EmployeeFaceRepo
from app.repo.employee_repo import EmployeeRepo
from app.schemas.attendance_schema import (
    AttendanceUpdate,
    EmployeeAttendanceByMonth,
    EmployeeAttendanceMonthResponse,
    OfficeDistanceResponse,
)
from app.utils.file_storage_service import FileService

_UNSET = object()


class AttendanceService:
    def __init__(
        self,
        attendance_record_repo: AttendanceRepo,
        attendance_evidence_repo: AttendanceEvidenceRepo,
        employee_repo: EmployeeRepo,
        db: AsyncSession,
        file_service: FileService,
        employee_face_repo: EmployeeFaceRepo,
        face_cache: FaceEmbeddingCache | None = None,
    ):
        self.db = db
        self.employee_repo = employee_repo
        self.file_service = file_service
        self.attendance_record_repo = attendance_record_repo
        self.attendance_evidence_repo = attendance_evidence_repo
        self.employee_face_repo = employee_face_repo
        self.face_cache = face_cache

    async def _get_stored_face_embedding(self, employee_id: uuid.UUID) -> list[float]:
        """Load employee's reference embedding from Redis cache or PostgreSQL."""
        if self.face_cache is not None:
            cached = await self.face_cache.get_embedding(employee_id)
            if cached is not None:
                return cached

        stored = await self.employee_face_repo.get_embedding_by_employee_id(employee_id)
        if not stored:
            raise FaceNotFound()

        if self.face_cache is not None:
            await self.face_cache.set_embedding(employee_id, stored)
        return stored

    async def _verify_live_face(
        self,
        employee_id: uuid.UUID,
        face_image: bytes,
        threshold: float = 0.65,
    ) -> float:
        """Verify live face capture against stored embedding under bounded inference concurrency."""
        store_embedding = await self._get_stored_face_embedding(employee_id)

        async with get_inference_semaphore():
            live_embedding = await asyncio.to_thread(
                extract_face_embedding_db,
                face_image,
            )

        face_similarity, _ = await asyncio.to_thread(
            arcface_match,
            live_embedding=live_embedding,
            stored_embedding=store_embedding,
        )
        if face_similarity <= threshold:
            raise FaceDoseNotMatch()
        return face_similarity

    @staticmethod
    def _is_number(value) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def _resolve_office_location(self, employee) -> dict | None:
        branch = getattr(employee, "branch", None)
        if (
            branch is not None
            and self._is_number(getattr(branch, "latitude", None))
            and self._is_number(getattr(branch, "longitude", None))
        ):
            raw_radius = getattr(branch, "geofencing", None)
            allowed_radius = raw_radius if self._is_number(raw_radius) else 100
            raw_branch_id = getattr(branch, "id", None)
            raw_branch_name = getattr(branch, "branch_name", None)
            return {
                "office_latitude": float(branch.latitude),
                "office_longitude": float(branch.longitude),
                "allowed_radius": allowed_radius,
                "location_source": "branch",
                "branch_id": raw_branch_id if isinstance(raw_branch_id, uuid.UUID) else None,
                "branch_name": raw_branch_name if isinstance(raw_branch_name, str) else None,
            }

        organisation = getattr(employee, "organisation", None)
        if (
            organisation is not None
            and self._is_number(getattr(organisation, "latitude", None))
            and self._is_number(getattr(organisation, "longitude", None))
        ):
            raw_radius = getattr(organisation, "allowed_radius", None)
            allowed_radius = raw_radius if self._is_number(raw_radius) else 100
            return {
                "office_latitude": float(organisation.latitude),
                "office_longitude": float(organisation.longitude),
                "allowed_radius": allowed_radius,
                "location_source": "organisation",
                "branch_id": None,
                "branch_name": None,
            }

        return None

    def _evaluate_office_distance(
        self,
        employee,
        employee_latitude: float,
        employee_longitude: float,
        enforce_geofence: bool,
        require_office_location: bool,
    ) -> dict | None:
        office = self._resolve_office_location(employee)
        if office is None:
            if require_office_location or enforce_geofence:
                raise OfficeLocationNotConfigured()
            return None

        try:
            distance = get_distance(
                office_latitude=office["office_latitude"],
                office_longitude=office["office_longitude"],
                employee_latitude=employee_latitude,
                employee_longitude=employee_longitude,
            )
        except ValueError as exc:
            raise InvalidLocationCoordinates(str(exc)) from exc

        distance_meters = round(float(getattr(distance, "meters", distance)), 2)
        distance_kilometers = round(distance_meters / 1000.0, 3)
        within_geofence = distance_meters <= office["allowed_radius"]

        logger.info(
            "Employee %s distance from %s: %sm (allowed: %sm)",
            getattr(employee, "employee_code", employee.id),
            office["location_source"],
            distance_meters,
            office["allowed_radius"],
        )

        if enforce_geofence and not within_geofence:
            logger.info(
                "Employee %s is not in the office premises (%sm > %sm)",
                getattr(employee, "employee_code", employee.id),
                distance_meters,
                office["allowed_radius"],
            )
            raise EmployeeNotInOfficePremises(
                distance_meters=distance_meters,
                allowed_radius=office["allowed_radius"],
            )

        return {
            "distance_meters": distance_meters,
            "distance_kilometers": distance_kilometers,
            "allowed_radius_meters": office["allowed_radius"],
            "within_geofence": within_geofence,
            "work_mode": employee.work_mode,
            "location_source": office["location_source"],
            "branch_id": office["branch_id"],
            "branch_name": office["branch_name"],
            "office_latitude": office["office_latitude"],
            "office_longitude": office["office_longitude"],
        }

    async def get_employee_distance_from_office(
        self,
        employee_id: uuid.UUID,
        organisation_id: uuid.UUID,
        employee_latitude: float,
        employee_longitude: float,
    ) -> OfficeDistanceResponse:
        """Calculate the employee's current geodesic distance from their branch or organisation office."""
        employee = await self.employee_repo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not employee:
            raise EmployeeNotFound()

        distance_info = self._evaluate_office_distance(
            employee=employee,
            employee_latitude=employee_latitude,
            employee_longitude=employee_longitude,
            enforce_geofence=False,
            require_office_location=True,
        )
        if distance_info is None:
            raise OfficeLocationNotConfigured()
        return OfficeDistanceResponse(**distance_info)

    async def punch_in_attendance(
        self,
        face_image: bytes,
        employee_latitude: float,
        employee_longitude: float,
        employee_id: uuid.UUID,
        organisation_id: uuid.UUID,
        existing_today: Attendance | None | object = _UNSET,
    ):
        employee = await self.employee_repo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not employee:
            raise EmployeeNotFound()

        is_wfo = employee.work_mode == WorkMode.WFO
        distance_info = self._evaluate_office_distance(
            employee=employee,
            employee_latitude=employee_latitude,
            employee_longitude=employee_longitude,
            enforce_geofence=is_wfo,
            require_office_location=is_wfo,
        )

        if existing_today is _UNSET:
            existing_today = await self.attendance_record_repo.get_employee_today_attendance(
                organisation_id=organisation_id,
                employee_id=employee_id,
            )
        if existing_today is not None and getattr(existing_today, "is_punchin", False) is True:
            logger.info("User Already Punched")
            raise TodayAttendanceAlreadyTaken()

        face_similarity = await self._verify_live_face(
            employee_id=employee_id,
            face_image=face_image,
        )
        captured_at = datetime.now()

        async with UnitOfWork(self.db):
            if isinstance(existing_today, Attendance):
                existing_today.branches = employee.organisation_branch_id
                existing_today.work_mode = employee.work_mode
                existing_today.punchin_time = captured_at.time()
                existing_today.is_punchin = True
                existing_today.status = AttendanceStatus.PRESENT
                attendance = await self.attendance_record_repo.flush_update(existing_today)
            else:
                attendance_model = Attendance(
                    organisation_id=organisation_id,
                    employee_id=employee_id,
                    branches=employee.organisation_branch_id,
                    work_mode=employee.work_mode,
                    attendance_date=date.today(),
                    punchin_time=captured_at.time(),
                    is_punchin=True,
                    status=AttendanceStatus.PRESENT,
                )
                attendance = await self.attendance_record_repo.create(attendance_model)
            storage_path = await asyncio.to_thread(
                self.file_service.save_attendance_image,
                organisation_id=str(organisation_id),
                employee_code=employee.employee_code,
                attendance_id=str(attendance.id),
                check_out_type=TypeAttendance.CHECKIN,
                captured_at=captured_at,
                image_bytes=face_image,
                extension="jpg",
            )
            evidence_model = AttendanceEvidence(
                attendance_record_id=attendance.id,
                face_match_score=face_similarity,
                type=TypeAttendance.CHECKIN,
                face_profile_url=storage_path,
            )
            await self.attendance_evidence_repo.create(evidence_model)

        attendance.distance_from_office_meters = (
            distance_info["distance_meters"] if distance_info else None
        )
        return attendance, storage_path

    async def punch_out_attendance(
        self,
        face_image: bytes,
        employee_latitude: float,
        employee_longitude: float,
        organisation_id: uuid.UUID,
        employee_id: uuid.UUID,
        existing_today: Attendance | None | object = _UNSET,
    ):
        employee = await self.employee_repo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not employee:
            logger.error("employee %s of organisation %s is not found", employee_id, organisation_id)
            raise EmployeeNotFound()

        is_wfo = employee.work_mode == WorkMode.WFO
        distance_info = self._evaluate_office_distance(
            employee=employee,
            employee_latitude=employee_latitude,
            employee_longitude=employee_longitude,
            enforce_geofence=is_wfo,
            require_office_location=is_wfo,
        )

        attendance_record = (
            await self.attendance_record_repo.get_employee_today_attendance(
                organisation_id=organisation_id,
                employee_id=employee_id,
            )
            if existing_today is _UNSET
            else existing_today
        )
        if not attendance_record:
            raise AttendanceNotFound()
        if getattr(attendance_record, "is_punchin", True) is False:
            raise NotPunchIn()
        if getattr(attendance_record, "is_punchout", False) is True:
            logger.info("Employee %s of Organisation %s Attendance Already Taken", employee_id, organisation_id)
            raise TodayAttendanceAlreadyTaken()

        face_similarity = await self._verify_live_face(
            employee_id=employee_id,
            face_image=face_image,
        )

        captured_at = datetime.now()
        async with UnitOfWork(self.db):
            attendance_record.is_punchout = True
            attendance_record.punchout_time = captured_at.time()
            attendance_punch_out = await self.attendance_record_repo.flush_update(attendance_record)

            storage_path = await asyncio.to_thread(
                self.file_service.save_attendance_image,
                organisation_id=str(organisation_id),
                employee_code=employee.employee_code,
                attendance_id=str(attendance_punch_out.id),
                check_out_type=TypeAttendance.CHECKOUT,
                captured_at=captured_at,
                image_bytes=face_image,
                extension="jpg",
            )
            evidence_model = AttendanceEvidence(
                attendance_record_id=attendance_punch_out.id,
                face_match_score=face_similarity,
                type=TypeAttendance.CHECKOUT,
                face_profile_url=storage_path,
            )
            await self.attendance_evidence_repo.create(evidence_model)

        attendance_punch_out.distance_from_office_meters = (
            distance_info["distance_meters"] if distance_info else None
        )
        return attendance_punch_out, storage_path

    async def get_today_attendance(self, organisation_id: uuid.UUID):
        attendance = await self.attendance_record_repo.get_today_attendance(organisation_id)
        if not attendance:
            raise AttendanceNotFound()
        return attendance

    async def get_employee_attendance(self, organisation_id: uuid.UUID, employee__id: uuid.UUID):
        attendance_record = await self.attendance_record_repo.get_employee_attendance(
            employee_id=employee__id,
            organisation_id=organisation_id,
        )
        if not attendance_record:
            raise AttendanceNotFound()
        return attendance_record

    async def get_month_attendance(
        self,
        month: int,
        organisation_id: uuid.UUID,
        year: int | None = None,
    ):
        target_year = year or date.today().year
        attendance_record = await self.attendance_record_repo.get_attendance_by_month(
            month,
            organisation_id,
            year=target_year,
        )
        if not attendance_record:
            raise AttendanceNotFound()
        return attendance_record

    async def get_employee_month_attendance(
        self,
        month: int,
        year: int,
        organisation_id: uuid.UUID,
        employee_id: uuid.UUID,
        page: int | None = None,
        page_size: int | None = None,
    ):
        records, total = await self.attendance_record_repo.get_employee_month_attendance(
            month=month,
            year=year,
            page=page,
            page_size=page_size,
            organisation_id=organisation_id,
            employee_id=employee_id,
        )

        data = []
        for attendance in records:
            punchin_face_profile = None
            punchout_face_profile = None
            for evidence in attendance.attendance_evidence:
                url = evidence.face_profile_url
                if url and not url.startswith(("/", "http://", "https://")):
                    url = f"/uploads/{url}"
                if evidence.type == TypeAttendance.CHECKIN:
                    punchin_face_profile = url
                elif evidence.type == TypeAttendance.CHECKOUT:
                    punchout_face_profile = url

            data.append(
                EmployeeAttendanceByMonth(
                    employee_code=attendance.employee.employee_code,
                    attendance_date=attendance.attendance_date,
                    punchin_time=attendance.punchin_time,
                    punchout_time=attendance.punchout_time,
                    punchin_face_profile=punchin_face_profile,
                    punchout_face_profile=punchout_face_profile,
                )
            )

        eff_page = page if page is not None else 1
        eff_page_size = page_size if page_size is not None else total

        return EmployeeAttendanceMonthResponse(
            data=data,
            page=eff_page,
            page_size=eff_page_size,
            total=total,
        )

    async def get_today_employee_attendance(
        self,
        organisation_id: uuid.UUID,
        employee_id: uuid.UUID,
    ):
        return await self.attendance_record_repo.get_employee_today_attendance(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )

    async def update_employee_attendance(
        self,
        organisation_id: uuid.UUID,
        attendance_update_schema: AttendanceUpdate,
    ):
        employee_id = await self.employee_repo.get_employee_id(
            organisation_id,
            employee_code=attendance_update_schema.employee_code,
        )
        if not employee_id:
            raise EmployeeNotFound()

        attendance_record = await self.attendance_record_repo.get_employee_attendance_by_date(
            attendance_date=attendance_update_schema.date,
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not attendance_record:
            raise AttendanceNotFound()

        return await self.attendance_record_repo.update(attendance_record, attendance_update_schema)

    async def absent_employee(self, organisation_id: uuid.UUID, attendance_date: date):
        employees = await self.employee_repo.get_all_employee(organisation_id)
        present_employee_ids = await self.attendance_record_repo.get_present_employee(
            organisation_id,
            attendance_date,
        )
        return [
            employee.employee_code
            for employee in employees
            if getattr(employee, "employee_status", EmployeeStatus.ACTIVE) == EmployeeStatus.ACTIVE
            and employee.id not in present_employee_ids
        ]

    async def marked_absent_employee(
        self,
        organisation_id: uuid.UUID,
        attendance_date: date,
        employee_code: str,
    ):
        employee = await self.employee_repo.get_employee_by_employee_code(
            organisation_id,
            employee_code=employee_code,
        )
        if not employee:
            raise EmployeeNotFound()

        existing = await self.attendance_record_repo.get_employee_attendance_by_date(
            employee_id=employee.id,
            organisation_id=organisation_id,
            attendance_date=attendance_date,
        )
        if existing:
            raise TodayAttendanceAlreadyTaken()

        absent_record = Attendance(
            organisation_id=organisation_id,
            employee_id=employee.id,
            branches=employee.organisation_branch_id,
            work_mode=employee.work_mode,
            attendance_date=attendance_date,
            punchin_time=None,
            punchout_time=None,
            is_punchin=False,
            is_punchout=False,
            status=AttendanceStatus.ABSENT,
        )
        return await self.attendance_record_repo.commit_create(absent_record)

    async def delete_employee_attendance(
        self,
        organisation_id: uuid.UUID,
        attendance_date: date,
        employee_code: str,
    ) -> None:
        employee_id = await self.employee_repo.get_employee_id(
            organisation_id,
            employee_code=employee_code,
        )
        if not employee_id:
            raise EmployeeNotFound()

        attendance_record = await self.attendance_record_repo.get_employee_attendance_by_date(
            attendance_date=attendance_date,
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not attendance_record:
            raise AttendanceNotFound()

        await self.attendance_record_repo.delete(attendance_record)

    async def get_employee_attendance_by_date(
        self,
        attendance_date: date,
        organisation_id: uuid.UUID,
        employee_id: uuid.UUID,
    ):
        return await self.attendance_record_repo.get_employee_attendance_by_date(
            attendance_date=attendance_date,
            organisation_id=organisation_id,
            employee_id=employee_id,
        )
