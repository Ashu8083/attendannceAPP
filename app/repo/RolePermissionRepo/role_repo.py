from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.organisation_role import OrganisationRoles
from app.models.permission_model import Permission


class RolePermissionRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_permission(self, permission: Permission) -> Permission:
        try:
            self.db.add(permission)
            await self.db.commit()
            await self.db.refresh(permission)
            return permission
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionRepo.create_permission: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_permissions(self, permissions: List[Permission]) -> List[Permission]:
        try:
            self.db.add_all(permissions)
            await self.db.commit()
            for permission in permissions:
                await self.db.refresh(permission)
            return permissions
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionRepo.create_permissions: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_permission_by_name(self, name: str) -> Permission | None:
        try:
            stmt = select(Permission).where(Permission.name == name)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionRepo.get_permission_by_name: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_permissions_by_names(self, names: List[str]) -> List[Permission]:
        try:
            stmt = select(Permission).where(Permission.name.in_(names))
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionRepo.get_permissions_by_names: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_default_roles(
        self,
        roles: List[OrganisationRoles],
    ) -> List[OrganisationRoles]:
        try:
            self.db.add_all(roles)
            await self.db.flush()
            for role in roles:
                await self.db.refresh(role)
            return roles
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionRepo.create_default_roles: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_all_permissions(self) -> List[Permission]:
        try:
            stmt = select(Permission)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionRepo.get_all_permissions: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
