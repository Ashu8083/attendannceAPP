from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_leave_service
from app.exceptions.custom_exception import PermissionDenied
from app.schemas.leave_request_schema import (
    LeaveApproval,
    LeaveRecordResponseList,
    LeaveResponse,
    LeaveResponseWithEmployeeCode,
    LeaveUpdate,
)
from app.service.leave_service import LeaveService

leave_manage_router = APIRouter(prefix="/leave-management", tags=["Leave Management"])


def _require_org_id(request: Request) -> UUID:
    org_id = request.state.auth.organisation_id
    if org_id is None:
        raise PermissionDenied()
    return org_id


@leave_manage_router.get(
    "/leave-approval/pending",
    response_model=List[LeaveResponseWithEmployeeCode],
    dependencies=[Depends(PermissionChecker("leave.view", "ORGANISATION"))],
)
async def get_pending_leaves(
    request: Request,
    leave_record_service: LeaveService = Depends(get_leave_service),
):
    records = await leave_record_service.get_pending_leave(
        organisation_id=_require_org_id(request)
    )
    return [
        LeaveResponseWithEmployeeCode(
            id=record.id,
            employee_code=record.employee.employee_code if record.employee else "",
            start_date=record.start_date,
            end_date=record.end_date,
            reason=record.reason,
            status=record.status,
            approved_by=record.approved_by,
            approved_at=record.approved_at,
        )
        for record in records
    ]


@leave_manage_router.get(
    "/leave-approval/pending/{employee_code}",
    response_model=LeaveRecordResponseList,
    dependencies=[Depends(PermissionChecker("leave.view", "ORGANISATION"))],
)
async def get_employee_leave_by_employee_id(
    request: Request,
    employee_code: str,
    leave_request_service: LeaveService = Depends(get_leave_service),
) -> LeaveRecordResponseList:
    return await leave_request_service.get_employee_pending_leave(
        employee_code=employee_code,
        organisation_id=_require_org_id(request),
    )


@leave_manage_router.get(
    "/leave-approval/approve/{department}",
    response_model=List[LeaveResponseWithEmployeeCode],
    dependencies=[Depends(PermissionChecker("leave.view", "ORGANISATION"))],
)
async def get_approved_leave(
    department: str,
    request: Request,
    leave_request_service: LeaveService = Depends(get_leave_service),
):
    return await leave_request_service.get_approved_leaves(
        organisation_id=_require_org_id(request),
        department_name=department,
    )


@leave_manage_router.get(
    "/leave-approval/rejected",
    response_model=List[LeaveResponseWithEmployeeCode],
    dependencies=[Depends(PermissionChecker("leave.view", "ORGANISATION"))],
)
async def get_rejected_leave(
    request: Request,
    employee_code: str | None = None,
    leave_request_service: LeaveService = Depends(get_leave_service),
):
    return await leave_request_service.get_rejected_leaves(
        organisation_id=_require_org_id(request),
        employee_code=employee_code,
    )


@leave_manage_router.get(
    "/leave-approval/{department_name}",
    response_model=List[LeaveResponseWithEmployeeCode],
    dependencies=[Depends(PermissionChecker("leave.view", "ORGANISATION"))],
)
async def get_leave_by_department_id(
    department_name: str,
    request: Request,
    leave_request_service: LeaveService = Depends(get_leave_service),
):
    return await leave_request_service.get_pending_leave_by_department(
        department_name,
        _require_org_id(request),
    )


@leave_manage_router.put(
    "/leave-update/{employee_code}",
    response_model=LeaveResponse,
    dependencies=[Depends(PermissionChecker("leave.update", "ORGANISATION"))],
)
async def update_leave(
    employee_code: str,
    leave_id: UUID,
    update_data: LeaveUpdate,
    request: Request,
    leave_request_service: LeaveService = Depends(get_leave_service),
):
    return await leave_request_service.update_employee_leave(
        organisation_id=_require_org_id(request),
        employee_code=employee_code,
        leave_id=leave_id,
        update_data=update_data,
    )


@leave_manage_router.put(
    "/leave-approval/{employee_code}",
    response_model=LeaveResponse,
    dependencies=[Depends(PermissionChecker("leave.approve", "ORGANISATION"))],
)
async def approve_leave(
    employee_code: str,
    leave_data: LeaveApproval,
    request: Request,
    leave_request_service: LeaveService = Depends(get_leave_service),
):
    updated = await leave_request_service.approve_leave(
        organisation_id=_require_org_id(request),
        leave_approve_schema=leave_data,
        approved_by=request.state.auth.user_id,
        employee_code=employee_code,
    )
    return LeaveResponse.model_validate(updated)


@leave_manage_router.put(
    "/leave-rejection/{employee_code}",
    response_model=LeaveResponse,
    dependencies=[Depends(PermissionChecker("leave.reject", "ORGANISATION"))],
)
async def reject_leave(
    employee_code: str,
    leave_data: LeaveApproval,
    request: Request,
    leave_request_service: LeaveService = Depends(get_leave_service),
):
    updated = await leave_request_service.reject_leaves(
        organisation_id=_require_org_id(request),
        leave_approve_schema=leave_data,
        approved_by=request.state.auth.user_id,
        employee_code=employee_code,
    )
    return LeaveResponse.model_validate(updated)
