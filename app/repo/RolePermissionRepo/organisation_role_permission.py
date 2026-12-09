from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging_config import logger
from app.enums.permission_scop import PermissionScopEnumUpdate
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.organisation_role import OrganisationRoles
from app.models.organisation_role_permission import OrganisationLevelRolePermissions
from app.models.permission_model import Permission


class OrganisationLevelRolePermissionsRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_role(self, role: OrganisationRoles) -> OrganisationRoles:
        try:
            self.db.add(role)
            await self.db.commit()
            await self.db.refresh(role)
            return role
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.create_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_role_permission(
        self,
        role_permission: OrganisationLevelRolePermissions,
    ) -> OrganisationLevelRolePermissions:
        try:
            self.db.add(role_permission)
            await self.db.commit()
            await self.db.refresh(role_permission)
            return role_permission
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.create_role_permission: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_role_permission_mapping(
        self,
        organisation_role_id: UUID,
        permission_id: UUID,
    ) -> OrganisationLevelRolePermissions | None:
        try:
            stmt = select(OrganisationLevelRolePermissions).where(
                OrganisationLevelRolePermissions.organisation_role_id == organisation_role_id,
                OrganisationLevelRolePermissions.permission_id == permission_id,
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_role_permission_mapping: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_role_permission(self, organisation_role_id: UUID) -> List[str]:
        try:
            stmt = (
                select(OrganisationLevelRolePermissions)
                .options(selectinload(OrganisationLevelRolePermissions.permission))
                .where(
                    OrganisationLevelRolePermissions.organisation_role_id == organisation_role_id
                )
            )
            result = await self.db.execute(stmt)
            role_permissions = result.scalars().all()
            return [rp.permission.name for rp in role_permissions if rp.permission]
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_role_permission: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_role(self, role_name: str, organisation_id: UUID) -> UUID | None:
        try:
            stmt = select(OrganisationRoles.id).where(
                OrganisationRoles.role_name == role_name,
                OrganisationRoles.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_role_details(
        self,
        role_name: str,
        organisation_id: UUID,
    ) -> OrganisationRoles | None:
        try:
            stmt = select(OrganisationRoles).where(
                OrganisationRoles.role_name == role_name,
                OrganisationRoles.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_role_details: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_all_role(self, organisation_id: UUID) -> List[OrganisationRoles]:
        try:
            stmt = select(OrganisationRoles).where(
                OrganisationRoles.organisation_id == organisation_id
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_all_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_permission_by_name(
        self,
        permission_name: str,
        organisation_only: bool = True,
    ) -> Permission | None:
        try:
            stmt = select(Permission).where(Permission.name == permission_name)
            if organisation_only:
                stmt = stmt.where(
                    Permission.assignable.is_(True),
                    Permission.scope == PermissionScopEnumUpdate.ORGANIZATION,
                )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_permission_by_name: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_role_permissions_bulk(
        self,
        mappings: List[OrganisationLevelRolePermissions],
    ) -> List[OrganisationLevelRolePermissions]:
        try:
            created: List[OrganisationLevelRolePermissions] = []
            for mapping in mappings:
                stmt = select(OrganisationLevelRolePermissions).where(
                    OrganisationLevelRolePermissions.organisation_role_id == mapping.organisation_role_id,
                    OrganisationLevelRolePermissions.permission_id == mapping.permission_id,
                )
                res = await self.db.execute(stmt)
                existing = res.scalars().first()
                if existing is not None:
                    created.append(existing)
                else:
                    self.db.add(mapping)
                    created.append(mapping)
            await self.db.commit()
            return created
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.create_role_permissions_bulk: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_all_permission_organisation(self) -> List[Permission]:
        try:
            stmt = select(Permission).where(
                Permission.assignable.is_(True),
                Permission.scope == PermissionScopEnumUpdate.ORGANIZATION,
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_all_permission_organisation: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_all_system_permission(self) -> List[Permission]:
        try:
            stmt = select(Permission).where(
                Permission.scope == PermissionScopEnumUpdate.SYSTEM,
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.get_all_system_permission: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def role_search_filter(
        self,
        role_id: UUID | None,
        permission_id: UUID | None,
        organisation_id: UUID,
    ) -> List[OrganisationLevelRolePermissions]:
        try:
            stmt = (
                select(OrganisationLevelRolePermissions)
                .join(
                    OrganisationRoles,
                    OrganisationLevelRolePermissions.organisation_role_id == OrganisationRoles.id,
                )
                .where(OrganisationRoles.organisation_id == organisation_id)
            )
            if role_id is not None:
                stmt = stmt.where(
                    OrganisationLevelRolePermissions.organisation_role_id == role_id
                )
            if permission_id is not None:
                stmt = stmt.where(
                    OrganisationLevelRolePermissions.permission_id == permission_id
                )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationLevelRolePermissionsRepo.role_search_filter: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
