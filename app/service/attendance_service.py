import asyncio
import uuid
from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.db.UnitOfWork import UnitOfWork
from app.enums.attandance_status import AttendanceStatus, TypeAttendance
from app.enums.work_mode import WorkMode
from app.exceptions.custom_exception import (
    AttendanceNotFound,
    EmployeeNotFound,
    EmployeeNotInOfficePremises,
    FaceDoseNotMatch,
    TodayAttendanceAlreadyTaken,
)
from app.face_model.face_embedding import extract_face_embedding_db
from app.face_model.face_matcher import arcface_match
from app.helperFunction.locationcheker import get_distance
from app.models.attendance_record_evidance import AttendanceEvidence
from app.models.attendance_record_model import Attendance
from app.repo.attendance_evidance_repo import AttendanceEvidenceRepo
from app.repo.attendance_record_repo import AttendanceRepo
from app.repo.employee_face_repo import EmployeeFaceRepo
from app.repo.employee_repo import EmployeeRepo
from app.schemas.attendance_schema import (
    AttendanceUpdate,
    EmployeeAttendanceByMonth,
    EmployeeAttendanceMonthResponse,
)
from app.utils.file_storage_service import FileService


class AttendanceService:
    def __init__(
        self,
        attendance_record_repo: AttendanceRepo,
        attendance_evidence_repo: AttendanceEvidenceRepo,
        employee_repo: EmployeeRepo,
        db: AsyncSession,
        file_service: FileService,
        employee_face_repo: EmployeeFaceRepo,
    ):
        self.db = db
        self.employee_repo = employee_repo
        self.file_service = file_service
        self.attendance_record_repo = attendance_record_repo
        self.attendance_evidence_repo = attendance_evidence_repo
        self.employee_face_repo = employee_face_repo

    async def punch_in_attendance(
        self,
        face_image: bytes,
        employee_latitude: float,
        employee_longitude: float,
        employee_id: uuid.UUID,
        organisation_id: uuid.UUID,
    ):
        employee = await self.employee_repo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not employee:
            raise EmployeeNotFound()

        if employee.work_mode == WorkMode.WFO:
            branch = getattr(employee, "branch", None)
            if (
                branch is not None
                and isinstance(getattr(branch, "latitude", None), (int, float))
                and isinstance(getattr(branch, "longitude", None), (int, float))
            ):
                office_lat = branch.latitude
                office_lon = branch.longitude
                allowed_radius = branch.geofencing
            else:
                office_lat = employee.organisation.latitude
                office_lon = employee.organisation.longitude
                allowed_radius = employee.organisation.allowed_radius

            distance = get_distance(
                office_latitude=office_lat,
                office_longitude=office_lon,
                employee_latitude=employee_latitude,
                employee_longitude=employee_longitude,
            )
            distance_meters = getattr(distance, "meters", distance)
            if distance_meters > allowed_radius:
                logger.info(f"Employee {employee.employee_code} is not in the office premises")
                raise EmployeeNotInOfficePremises()

        existing = await self.attendance_record_repo.get_today_punch_in(
            organisation_id=organisation_id,
            employee_id=employee_id,
        )
        if existing:
            logger.info("User Already Punched")
            raise TodayAttendanceAlreadyTaken()

        live_embedding = await asyncio.to_thread(extract_face_embedding_db, face_image)
        store_embedding = await self.employee_face_repo.get_embedding_by_employee_id(employee_id)
        threshold = 0.65
        face_similarity, _ = await asyncio.to_thread(
            arcface_match,
            live_embedding=live_embedding,
            stored_embedding=store_embedding,
        )
        captured_at = datetime.now()

        if face_similarity <= threshold:
            raise FaceDoseNotMatch()

        async with UnitOfWork(self.db):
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

        return attendance, storage_path

    async def punch_out_attendance(
        self,
        face_image: bytes,
        employee_latitude: float,
        employee_longitude: float,
        organisation_id: uuid.UUID,
        employee_id: uuid.UUID,
    ):
        employee = await self.employee_repo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not employee:
            logger.error("employee %s of organisation %s is not found", employee_id, organisation_id)
            raise EmployeeNotFound()

        already_out = await self.attendance_record_repo.get_today_punch_out(
            organisation_id=organisation_id,
            employee_id=employee_id,
        )
        if already_out:
            logger.info("Employee %s of Organisation %s Attendance Already Taken", employee_id, organisation_id)
            raise TodayAttendanceAlreadyTaken()

        if employee.work_mode == WorkMode.WFO:
            branch = getattr(employee, "branch", None)
            if (
                branch is not None
                and isinstance(getattr(branch, "latitude", None), (int, float))
                and isinstance(getattr(branch, "longitude", None), (int, float))
            ):
                office_lat = branch.latitude
                office_lon = branch.longitude
                allowed_radius = branch.geofencing
            else:
                office_lat = employee.organisation.latitude
                office_lon = employee.organisation.longitude
                allowed_radius = employee.organisation.allowed_radius

            distance = get_distance(
                office_latitude=office_lat,
                office_longitude=office_lon,
                employee_longitude=employee_longitude,
                employee_latitude=employee_latitude,
            )
            distance_meters = getattr(distance, "meters", distance)
            if distance_meters > allowed_radius:
                logger.error("Employee %s is not in the office premises", employee_id)
                raise EmployeeNotInOfficePremises()

        attendance_record = await self.attendance_record_repo.get_employee_today_attendance(
            organisation_id=organisation_id,
            employee_id=employee_id,
        )
        if not attendance_record:
            raise AttendanceNotFound()

        live_embedding = await asyncio.to_thread(extract_face_embedding_db, face_image)
        store_embedding = await self.employee_face_repo.get_embedding_by_employee_id(employee_id)
        threshold = 0.65
        face_similarity, _ = await asyncio.to_thread(
            arcface_match,
            live_embedding=live_embedding,
            stored_embedding=store_embedding,
        )

        if face_similarity <= threshold:
            raise FaceDoseNotMatch()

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

    async def get_month_attendance(self, month: int, organisation_id: uuid.UUID):
        attendance_record = await self.attendance_record_repo.get_attendance_by_month(
            month,
            organisation_id,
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
                if evidence.type == TypeAttendance.CHECKIN:
                    punchin_face_profile = evidence.face_profile_url
                elif evidence.type == TypeAttendance.CHECKOUT:
                    punchout_face_profile = evidence.face_profile_url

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
            return None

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
            if employee.id not in present_employee_ids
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
            raise ValueError("Attendance record already exists")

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
