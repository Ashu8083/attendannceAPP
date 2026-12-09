from typing import List

from fastapi import APIRouter, Depends, Security
from fastapi.security import HTTPBearer

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_role_system_role_service
from app.schemas.role_schema import (
    CreateRoleSchema,
    ListOFPermissions,
    PermissionResponse,
    SystemRoleResponse as SystemRoles,
)
from app.service.role_services.system_role_permission_service import SystemRoleService

bearer_scheme = HTTPBearer()

system_role_router = APIRouter(
    prefix="/system-roles",
    tags=["System Roles"],
)


@system_role_router.post(
    "/create-role",
    response_model=SystemRoles,
    dependencies=[Depends(PermissionChecker("system_role.create", "SYSTEM"))],
)
async def create_role(
    data: CreateRoleSchema,
    service: SystemRoleService = Depends(get_role_system_role_service),
):
    return await service.create_role(data)


@system_role_router.get(
    "",
    response_model=List[SystemRoles],
    dependencies=[Depends(PermissionChecker("system_role.view", "SYSTEM"))],
)
async def get_all_roles(
    service: SystemRoleService = Depends(get_role_system_role_service),
):
    return await service.get_all_roles()


@system_role_router.get(
    "/{role_name}",
    response_model=SystemRoles,
    dependencies=[Depends(PermissionChecker("system_role.view", "SYSTEM"))],
)
async def get_role(
    role_name: str,
    service: SystemRoleService = Depends(get_role_system_role_service),
):
    return await service.get_role_details(role_name)


@system_role_router.delete(
    "/{role_name}",
    dependencies=[Depends(PermissionChecker("system_role.delete", "SYSTEM"))],
)
async def delete_role(
    role_name: str,
    service: SystemRoleService = Depends(get_role_system_role_service),
):
    await service.delete_role(role_name)
    return {"message": "Role deleted successfully"}


@system_role_router.post(
    "/{role_name}/permissions",
    dependencies=[Depends(PermissionChecker("system_role.permission.assign", "SYSTEM"))],
)
async def assign_permissions(
    role_name: str,
    permissions: ListOFPermissions,
    service: SystemRoleService = Depends(get_role_system_role_service),
):
    return await service.create_role_permissions(
        role_name=role_name,
        permissions=permissions,
    )


@system_role_router.get(
    "/{role_name}/permissions",
    response_model=List[str],
    dependencies=[Depends(PermissionChecker("system_role.permission.view", "SYSTEM"))],
)
async def get_role_permissions(
    role_name: str,
    service: SystemRoleService = Depends(get_role_system_role_service),
):
    return await service.get_role_permissions(role_name)


@system_role_router.get(
    "/permissions/all",
    response_model=List[PermissionResponse],
    dependencies=[Depends(PermissionChecker("permission.view", "SYSTEM"))],
)
async def get_all_system_permissions(
    credentials=Security(bearer_scheme),
    service: SystemRoleService = Depends(get_role_system_role_service),
):
    return await service.get_all_system_permissions()


@system_role_router.post(
    "/assign-role-system-level",
    dependencies=[Depends(PermissionChecker("system_role.permission.assign", "SYSTEM"))],
)
async def assign_role_employee(
    user_email: str,
    user_role: str,
    permission_list: ListOFPermissions | None = None,
    system_service: SystemRoleService = Depends(get_role_system_role_service),
):
    return await system_service.assign_sytem_role_permission(
        user_email=user_email,
        user_role=user_role,
        permission_list=permission_list,
    )
