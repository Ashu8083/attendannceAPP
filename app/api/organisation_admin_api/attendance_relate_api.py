from datetime import date

from fastapi import APIRouter, Depends, Request

from app.auth.permission_check import PermissionChecker
from app.core.logging_config import logger
from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_attendance_service
from app.helperFunction.date_parser import parse_date_query
from app.schemas.attendance_schema import AttendanceResponse, AttendanceUpdate
from app.service.attendance_service import AttendanceService

attendance_manager = APIRouter(prefix="/attendance-manage", tags=["attendance management"])


@attendance_manager.patch(
    "/update",
    response_model=AttendanceResponse,
    dependencies=[Depends(PermissionChecker("attendance.update", "ORGANISATION"))],
)
async def update_attendance(
    request: Request,
    attendance_update_schema: AttendanceUpdate,
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    attendance_update = await attendance_service.update_employee_attendance(
        organisation_id=request.state.auth.organisation_id,
        attendance_update_schema=attendance_update_schema,
    )
    logger.info(
        "attendance updated by %s from %s organisation for %s",
        request.state.auth.user_id,
        request.state.auth.organisation_id,
        attendance_update_schema.model_dump(),
    )
    return attendance_update


@attendance_manager.get(
    "/absent-list",
    dependencies=[Depends(PermissionChecker("attendance.view", "ORGANISATION"))],
)
@attendance_manager.get(
    "/abesent-list",
    deprecated=True,
    dependencies=[Depends(PermissionChecker("attendance.view", "ORGANISATION"))],
)
async def absent_list(
    request: Request,
    attendance_date: date = Depends(parse_date_query),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    return await attendance_service.absent_employee(
        attendance_date=attendance_date,
        organisation_id=request.state.auth.organisation_id,
    )


@attendance_manager.post(
    "/mark-absent",
    response_model=AttendanceResponse,
    dependencies=[Depends(PermissionChecker("attendance.update", "ORGANISATION"))],
)
async def mark_absent(
    employee_code: str,
    request: Request,
    attendance_date: date = Depends(parse_date_query),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    return await attendance_service.marked_absent_employee(
        organisation_id=request.state.auth.organisation_id,
        employee_code=employee_code,
        attendance_date=attendance_date,
    )


@attendance_manager.delete(
    "/delete-attendance",
    dependencies=[Depends(PermissionChecker("attendance.update", "ORGANISATION"))],
)
async def delete_attendance(
    employee_code: str,
    request: Request,
    attendance_date: date = Depends(parse_date_query),
    attendance_service: AttendanceService = Depends(get_attendance_service),
):
    await attendance_service.delete_employee_attendance(
        organisation_id=request.state.auth.organisation_id,
        employee_code=employee_code,
        attendance_date=attendance_date,
    )
    return CommonJSONResponse(
        message="Attendance deleted successfully",
        content={"employee_code": employee_code, "date": attendance_date},
    )
