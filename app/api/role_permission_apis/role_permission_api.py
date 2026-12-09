from fastapi import APIRouter, Depends

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_permission_service
from app.schemas.role_schema import CreatePermision, PermissionResponse
from app.service.role_services.permission_service import RoleService

permission_router: APIRouter = APIRouter(prefix="/role", tags=["role"])


@permission_router.post(
    "/create-permission",
    response_model=PermissionResponse,
    dependencies=[Depends(PermissionChecker("permission.create", "SYSTEM"))],
)
async def create_permission(
    permission: CreatePermision,
    permission_service: RoleService = Depends(get_permission_service),
):
    return await permission_service.create_permission(permission)
