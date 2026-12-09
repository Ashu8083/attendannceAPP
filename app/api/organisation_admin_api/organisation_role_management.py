from typing import List

from fastapi import APIRouter, Depends, Request, status

from app.auth.permission_check import PermissionChecker
from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_organisation_role_service
from app.schemas.role_schema import (
    CreateRoleSchema,
    ListOFPermissions,
    OrganisationRoleResponse as OrganisationRoles,
    PermissionResponse,
)
from app.service.role_services.organisation_role_permission_service import (
    OrganisationRolePermissionService,
)

role_management_router = APIRouter(
    prefix="/organisation-role-management",
    tags=["Organisation Role Management"],
)


@role_management_router.post(
    "/create-role",
    dependencies=[Depends(PermissionChecker("role.manager", "ORGANISATION"))],
)
async def create_role(
    role_schema: CreateRoleSchema,
    request: Request,
    service: OrganisationRolePermissionService = Depends(get_organisation_role_service),
):
    return await service.create_role(
        organisation_id=request.state.auth.organisation_id,
        role_schema=role_schema,
    )


@role_management_router.get(
    "/get-all-role",
    response_model=List[OrganisationRoles],
    dependencies=[Depends(PermissionChecker("role.view", "ORGANISATION"))],
)
async def get_all_roles(
    request: Request,
    service: OrganisationRolePermissionService = Depends(get_organisation_role_service),
):
    roles = await service.get_all_roles(organisation_id=request.state.auth.organisation_id)
    return CommonJSONResponse(
        status_code=status.HTTP_200_OK,
        content=roles,
        message="roles fetched successfully",
    )


@role_management_router.get(
    "/get-role-by-name/{role_name}",
    response_model=OrganisationRoles,
    dependencies=[Depends(PermissionChecker("role.view", "ORGANISATION"))],
)
async def get_role(
    role_name: str,
    request: Request,
    service: OrganisationRolePermissionService = Depends(get_organisation_role_service),
):
    role = await service.get_role(
        organisation_id=request.state.auth.organisation_id,
        role_name=role_name,
    )
    return CommonJSONResponse(
        content=role,
        message="role fetched successfully",
        status_code=status.HTTP_200_OK,
    )


@role_management_router.post(
    "/assign-permission-role/{role_name}/permissions",
    response_model=OrganisationRoles,
    dependencies=[Depends(PermissionChecker("role.manager", "ORGANISATION"))],
)
async def assign_permissions(
    role_name: str,
    permissions: ListOFPermissions,
    request: Request,
    service: OrganisationRolePermissionService = Depends(get_organisation_role_service),
):
    assigned = await service.assign_permissions(
        organisation_id=request.state.auth.organisation_id,
        role_name=role_name,
        permissions=permissions,
    )
    return CommonJSONResponse(
        status_code=status.HTTP_200_OK,
        content=assigned,
        message="permissions fetched successfully",
    )


@role_management_router.get(
    "/roles/{role_name}/permissions",
    response_model=List[str],
    dependencies=[Depends(PermissionChecker("role.view", "ORGANISATION"))],
)
async def get_role_permissions(
    role_name: str,
    request: Request,
    service: OrganisationRolePermissionService = Depends(get_organisation_role_service),
):
    role_permissions = await service.get_all_permission_for_role(
        organisation_id=request.state.auth.organisation_id,
        role_name=role_name,
    )
    return CommonJSONResponse(
        content=role_permissions,
        message="RolePermission fetched successfully",
        status_code=status.HTTP_200_OK,
    )


@role_management_router.get(
    "/get-all-permissions",
    response_model=List[PermissionResponse],
    dependencies=[Depends(PermissionChecker("role.view", "ORGANISATION"))],
)
async def get_organisation_permissions(
    service: OrganisationRolePermissionService = Depends(get_organisation_role_service),
):
    permissions = await service.get_all_permission_organisation()
    return CommonJSONResponse(
        content=[PermissionResponse.model_validate(perm) for perm in permissions],
        message="permissions fetched successfully",
        status_code=status.HTTP_200_OK,
    )
