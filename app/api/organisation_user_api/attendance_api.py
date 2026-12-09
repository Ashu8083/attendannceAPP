from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Security,
    UploadFile,
    status,
)
from fastapi.security import HTTPBearer

from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_attendance_service
from app.enums.attandance_status import TypeAttendance
from app.exceptions.custom_exception import EmployeeNotFound
from app.helperFunction.date_parser import parse_date_query
from app.schemas.attendance_schema import (
    AttendanceResponse,
    EmployeeAttendanceMonthResponse,
    OfficeDistanceResponse,
)
from app.service.attendance_service import AttendanceService

bearer_scheme = HTTPBearer()
attendance_router = APIRouter(prefix="/employee/attendance", tags=["Employee Attendance"])

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _require_employee_id(request: Request):
    auth = getattr(request.state, "auth", None)
    employee_id = getattr(auth, "employee_id", None) if auth else None
    if employee_id is None:
        raise EmployeeNotFound()
    return employee_id, auth.organisation_id


def _to_upload_url(path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith(("/", "http://", "https://")):
        return path
    return f"/uploads/{path}"


async def _read_validated_image(face_image: UploadFile) -> bytes:
    if face_image.content_type and face_image.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPG, PNG, and WEBP images are allowed",
        )
    image_bytes = await face_image.read(MAX_IMAGE_BYTES + 1)
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded face image is empty",
        )
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Face image exceeds 5MB limit",
        )
    return image_bytes


def _distance_payload(attendance) -> dict[str, float | None]:
    raw_distance = getattr(attendance, "distance_from_office_meters", None)
    if isinstance(raw_distance, (int, float)) and not isinstance(raw_distance, bool):
        meters = round(float(raw_distance), 2)
        return {
            "distance_meters": meters,
            "distance_kilometers": round(meters / 1000.0, 3),
        }
    return {"distance_meters": None, "distance_kilometers": None}


@attendance_router.post(
    "/punch-in",
    response_model=AttendanceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def punch_in_attendance(
    request: Request,
    employee_latitude: float = Query(..., ge=-90, le=90),
    employee_longitude: float = Query(..., ge=-180, le=180),
    face_image: UploadFile = File(...),
    credentials=Security(bearer_scheme),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    employee_id, organisation_id = _require_employee_id(request)
    image_bytes = await _read_validated_image(face_image)

    existing_attendance = await attendance_service.get_today_employee_attendance(
        employee_id=employee_id,
        organisation_id=organisation_id,
    )

    if not existing_attendance or not getattr(existing_attendance, "is_punchin", False):
        attendance, storage_path = await attendance_service.punch_in_attendance(
            employee_id=employee_id,
            organisation_id=organisation_id,
            employee_latitude=employee_latitude,
            employee_longitude=employee_longitude,
            face_image=image_bytes,
            existing_today=existing_attendance,
        )
        return CommonJSONResponse(
            message="Punch-in successful",
            content={
                "punchin_time": attendance.punchin_time,
                "punchout_time": attendance.punchout_time,
                "face_profile": _to_upload_url(storage_path),
                **_distance_payload(attendance),
            },
            status_code=status.HTTP_201_CREATED,
        )

    return CommonJSONResponse(
        message="Attendance Already Punched",
        content={
            "punchin_time": existing_attendance.punchin_time,
            "punchout_time": existing_attendance.punchout_time,
        },
        status_code=status.HTTP_409_CONFLICT,
    )


@attendance_router.post(
    "/punch-out",
    response_model=AttendanceResponse,
)
async def punch_out_attendance(
    request: Request,
    employee_latitude: float = Query(..., ge=-90, le=90),
    employee_longitude: float = Query(..., ge=-180, le=180),
    face_image: UploadFile = File(...),
    credentials=Security(bearer_scheme),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    employee_id, organisation_id = _require_employee_id(request)
    existing_attendance = await attendance_service.get_today_employee_attendance(
        employee_id=employee_id,
        organisation_id=organisation_id,
    )
    if not existing_attendance or not getattr(existing_attendance, "is_punchin", False):
        return CommonJSONResponse(
            message="No punch-in record found for today",
            content=None,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if existing_attendance.is_punchout:
        return CommonJSONResponse(
            message="Attendance Already Punched Out",
            content={
                "punchin_time": existing_attendance.punchin_time,
                "punchout_time": existing_attendance.punchout_time,
            },
            status_code=status.HTTP_409_CONFLICT,
        )

    image_bytes = await _read_validated_image(face_image)
    attendance_punch_out, storage_path = await attendance_service.punch_out_attendance(
        employee_id=employee_id,
        organisation_id=organisation_id,
        employee_latitude=employee_latitude,
        employee_longitude=employee_longitude,
        face_image=image_bytes,
        existing_today=existing_attendance,
    )
    return CommonJSONResponse(
        message="Punch-out successful",
        content={
            "punchin_time": attendance_punch_out.punchin_time,
            "punchout_time": attendance_punch_out.punchout_time,
            "face_profile": _to_upload_url(storage_path),
            **_distance_payload(attendance_punch_out),
        },
    )


@attendance_router.get("/distance", response_model=OfficeDistanceResponse)
async def get_office_distance(
    request: Request,
    employee_latitude: float = Query(..., ge=-90, le=90),
    employee_longitude: float = Query(..., ge=-180, le=180),
    credentials=Security(bearer_scheme),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    employee_id, organisation_id = _require_employee_id(request)
    distance_info = await attendance_service.get_employee_distance_from_office(
        employee_id=employee_id,
        organisation_id=organisation_id,
        employee_latitude=employee_latitude,
        employee_longitude=employee_longitude,
    )
    return CommonJSONResponse(
        message="Office distance calculated successfully",
        content=distance_info,
    )


def _format_attendance_day(attendance) -> dict:
    punchin_face = None
    punchout_face = None
    if hasattr(attendance, "attendance_evidence") and attendance.attendance_evidence:
        for ev in attendance.attendance_evidence:
            if ev.type == TypeAttendance.CHECKIN:
                punchin_face = _to_upload_url(ev.face_profile_url)
            elif ev.type == TypeAttendance.CHECKOUT:
                punchout_face = _to_upload_url(ev.face_profile_url)

    return {
        "punchin_time": attendance.punchin_time,
        "punchout_time": attendance.punchout_time,
        "face_profile": punchin_face or punchout_face,
        "punchin_face_profile": punchin_face,
        "punchout_face_profile": punchout_face,
        "is_punchin": attendance.is_punchin,
        "is_punchout": attendance.is_punchout,
        "status": attendance.status,
        "work_mode": attendance.work_mode,
        "attendance_date": attendance.attendance_date,
    }


@attendance_router.get("/today", response_model=AttendanceResponse)
@attendance_router.get("/today-attendance", response_model=AttendanceResponse)
async def get_today_attendance(
    request: Request,
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    employee_id, organisation_id = _require_employee_id(request)
    attendance = await attendance_service.get_today_employee_attendance(
        employee_id=employee_id,
        organisation_id=organisation_id,
    )
    if not attendance:
        return CommonJSONResponse(
            message="No attendance record found for today",
            content=None,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return CommonJSONResponse(
        message="Today attendance retrieved successfully",
        content=_format_attendance_day(attendance),
    )


@attendance_router.get("/self-attendance", response_model=AttendanceResponse)
async def attendance_view(
    request: Request,
    attendance_date: date = Depends(parse_date_query),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    employee_id, organisation_id = _require_employee_id(request)
    attendance = await attendance_service.get_employee_attendance_by_date(
        attendance_date,
        organisation_id=organisation_id,
        employee_id=employee_id,
    )
    if not attendance:
        return CommonJSONResponse(
            message=f"No attendance record found for {attendance_date}",
            content=None,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return CommonJSONResponse(
        message="Attendance retrieved successfully",
        content=_format_attendance_day(attendance),
    )


@attendance_router.get("/month-attendance", response_model=EmployeeAttendanceMonthResponse)
@attendance_router.get(
    "/employee/month-attendance",
    response_model=EmployeeAttendanceMonthResponse,
    deprecated=True,
)
async def get_employee_month_attendance(
    request: Request,
    month: int = Query(..., ge=1, le=12),
    year: int = Query(..., ge=2020),
    page: int | None = Query(None, ge=1),
    page_size: int | None = Query(None, ge=1, le=100),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    employee_id, organisation_id = _require_employee_id(request)
    month_data = await attendance_service.get_employee_month_attendance(
        month=month,
        year=year,
        page=page,
        page_size=page_size,
        organisation_id=organisation_id,
        employee_id=employee_id,
    )
    return CommonJSONResponse(
        message="Monthly attendance retrieved successfully",
        content=month_data,
    )
