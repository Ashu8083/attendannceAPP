from typing import List
from uuid import UUID

from fastapi import HTTPException, status

from app.models.organisation_role import OrganisationRoles
from app.models.organisation_role_permission import OrganisationLevelRolePermissions
from app.models.permission_model import Permission
from app.repo.RolePermissionRepo.organisation_role_permission import (
    OrganisationLevelRolePermissionsRepo,
)
from app.schemas.role_schema import CreateRoleSchema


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
            raise HTTPException(status_code=status.HTTP_409_CONFLICT)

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
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        return role

    async def get_all_roles(self, organisation_id: UUID) -> List[OrganisationRoles]:
        all_roles = await self.repo.get_all_role(organisation_id=organisation_id)
        if not all_roles:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No roles found please create one first",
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
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No roles found please create one first",
            )
        return await self.repo.get_role_permission(role_id)

    async def get_all_permission_organisation(self) -> List[Permission]:
        permissions = await self.repo.get_all_permission_organisation()
        if not permissions:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        return permissions

    async def create_role_permision(self, organisation_role_id: UUID, permission_id: UUID):
        existing = await self.repo.get_role_permission_mapping(
            organisation_role_id=organisation_role_id,
            permission_id=permission_id,
        )
        if existing:
            raise ValueError("role permission already exists")

        mapping = OrganisationLevelRolePermissions(
            organisation_role_id=organisation_role_id,
            permission_id=permission_id,
        )
        return await self.repo.create_role_permission(mapping)

    async def default_role_permission(self, organisation_id: UUID):
        admin_permission = await self.repo.get_all_role(organisation_id=organisation_id)
        if not admin_permission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        return admin_permission
