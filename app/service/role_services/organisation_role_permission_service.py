from typing import List
from uuid import UUID

from app.exceptions.custom_exception import (
    PermissionAlreadyExist,
    PermissionNotFound,
    RoleAlreadyExist,
    RoleNotFound,
)
from app.exceptions.exception import AppException
from app.models.organisation_role import OrganisationRoles
from app.models.organisation_role_permission import OrganisationLevelRolePermissions
from app.models.permission_model import Permission
from app.repo.RolePermissionRepo.organisation_role_permission import (
    OrganisationLevelRolePermissionsRepo,
)
from app.schemas.role_schema import CreateRoleSchema, ListOFPermissions


class OrganisationRolePermissionService:
    def __init__(self, org_role_permission_repo: OrganisationLevelRolePermissionsRepo):
        self.repo = org_role_permission_repo

    async def create_role(
        self,
        organisation_id: UUID,
        role_schema: CreateRoleSchema,
    ) -> OrganisationRoles:
        existing_role = await self.repo.get_role(
            role_name=role_schema.name,
            organisation_id=organisation_id,
        )
        if existing_role:
            raise RoleAlreadyExist()

        role_model = OrganisationRoles(
            organisation_id=organisation_id,
            role_name=role_schema.name,
            description=role_schema.description,
        )
        return await self.repo.create_role(role_model)

    async def get_role(self, organisation_id: UUID, role_name: str) -> OrganisationRoles:
        role = await self.repo.get_role_details(
            role_name=role_name,
            organisation_id=organisation_id,
        )
        if not role:
            raise RoleNotFound(role_name=role_name)
        return role

    async def get_all_roles(self, organisation_id: UUID) -> List[OrganisationRoles]:
        all_roles = await self.repo.get_all_role(organisation_id=organisation_id)
        if not all_roles:
            raise AppException(
                message="No roles found please create one first",
                status_code=404,
                error_code="ROLE_NOT_FOUND",
            )
        return all_roles

    async def get_all_permission_for_role(
        self,
        organisation_id: UUID,
        role_name: str,
    ) -> List[str]:
        role_id = await self.repo.get_role(
            role_name=role_name,
            organisation_id=organisation_id,
        )
        if not role_id:
            raise RoleNotFound(role_name=role_name)
        return await self.repo.get_role_permission(role_id)

    async def get_all_permission_organisation(self) -> List[Permission]:
        permissions = await self.repo.get_all_permission_organisation()
        if not permissions:
            raise AppException(
                message="No assignable organisation permissions found",
                status_code=404,
                error_code="PERMISSION_NOT_FOUND",
            )
        return permissions

    async def assign_permissions(
        self,
        organisation_id: UUID,
        role_name: str,
        permissions: ListOFPermissions,
    ) -> List[str]:
        role_id = await self.repo.get_role(
            role_name=role_name,
            organisation_id=organisation_id,
        )
        if not role_id:
            raise RoleNotFound(role_name=role_name)

        mappings: List[OrganisationLevelRolePermissions] = []
        for perm_data in permissions.permissions:
            permission = await self.repo.get_permission_by_name(
                permission_name=perm_data.name,
                organisation_only=True,
            )
            if not permission:
                raise PermissionNotFound(perm_data.name)
            mappings.append(
                OrganisationLevelRolePermissions(
                    organisation_role_id=role_id,
                    permission_id=permission.id,
                )
            )

        await self.repo.create_role_permissions_bulk(mappings)
        return await self.repo.get_role_permission(role_id)

    async def create_role_permision(self, organisation_role_id: UUID, permission_id: UUID):
        existing = await self.repo.get_role_permission_mapping(
            organisation_role_id=organisation_role_id,
            permission_id=permission_id,
        )
        if existing:
            raise PermissionAlreadyExist()

        mapping = OrganisationLevelRolePermissions(
            organisation_role_id=organisation_role_id,
            permission_id=permission_id,
        )
        return await self.repo.create_role_permission(mapping)

    async def default_role_permission(self, organisation_id: UUID):
        admin_permission = await self.repo.get_all_role(organisation_id=organisation_id)
        if not admin_permission:
            raise RoleNotFound()
        return admin_permission
