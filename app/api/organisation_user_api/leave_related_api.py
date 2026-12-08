from fastapi import APIRouter, Depends, Request, Security
from fastapi.security import HTTPBearer

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_leave_service
from app.schemas.leave_request_schema import LeaveCreate, LeaveResponse
from app.service.leave_service import LeaveService

leave_request_router = APIRouter(
    prefix="/leave-request",
    tags=["leave-request"],
)
bearer_scheme = HTTPBearer()


@leave_request_router.post("/request-leave", response_model=LeaveResponse)
async def create_leave_request(
    request: Request,
    leave_request_schema: LeaveCreate,
    credentials=Security(bearer_scheme),
    leave_service: LeaveService = Depends(get_leave_service),
):
    return await leave_service.apply_leave(
        leave_request_schema,
        employee_id=request.state.auth.employee_id,
        organisation_id=request.state.auth.organisation_id,
    )


@leave_request_router.get(
    "/leave-list",
    response_model=LeaveResponse,
    dependencies=[Depends(PermissionChecker("leave.self.request", "ORGANISATION"))],
)
async def get_employee_leave_list(
    request: Request,
    leave_service: LeaveService = Depends(get_leave_service),
):
    return await leave_service.get_employee_leave(
        request.state.auth.employee_id,
        organisation_id=request.state.auth.organisation_id,
    )
