from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging_config import logger
from app.enums.permission_scop import PermissionScopEnumUpdate
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.permission_model import Permission
from app.models.system_role_permission import SystemRolePermissions
from app.models.system_roles import SystemRoles
from app.models.user_role import UserRole


class SystemRoleRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_role(self, role: SystemRoles) -> SystemRoles:
        try:
            self.db.add(role)
            await self.db.commit()
            await self.db.refresh(role)
            return role
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SystemRoleRepo.create_role: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_role(self, role_name: str) -> SystemRoles | None:
        try:
            stmt = select(SystemRoles).where(SystemRoles.role_name == role_name)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SystemRoleRepo.get_role: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_role_id(self, role_name: str) -> UUID | None:
        try:
            stmt = select(SystemRoles.id).where(SystemRoles.role_name == role_name)
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SystemRoleRepo.get_role_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_role_by_id(self, role_id: UUID) -> SystemRoles | None:
        try:
            stmt = select(SystemRoles).where(SystemRoles.id == role_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SystemRoleRepo.get_role_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_all_roles(self) -> List[SystemRoles]:
        try:
            stmt = select(SystemRoles)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SystemRoleRepo.get_all_roles: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete_role(self, role: SystemRoles) -> None:
        try:
            await self.db.delete(role)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SystemRoleRepo.delete_role: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_permission(
        self,
        permission_name: str,
        system_only: bool = False,
    ) -> Permission | None:
        try:
            stmt = select(Permission).where(Permission.name == permission_name)
            if system_only:
                stmt = stmt.where(Permission.scope == PermissionScopEnumUpdate.SYSTEM)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SystemRoleRepo.get_permission: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_all_system_permissions(self) -> List[Permission]:
        try:
            stmt = select(Permission).where(
                Permission.scope == PermissionScopEnumUpdate.SYSTEM
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SystemRoleRepo.get_all_system_permissions: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_role_permissions_system(
        self,
        role_permissions: List[SystemRolePermissions],
    ) -> None:
        try:
            for rp in role_permissions:
                stmt = select(SystemRolePermissions).where(
                    SystemRolePermissions.system_roles_id == rp.system_roles_id,
                    SystemRolePermissions.permission_id == rp.permission_id,
                )
                res = await self.db.execute(stmt)
                if not res.scalars().first():
                    self.db.add(rp)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SystemRoleRepo.create_role_permissions_system: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_role_permissions(self, role_id: UUID) -> List[str]:
        try:
            stmt = (
                select(SystemRolePermissions)
                .options(selectinload(SystemRolePermissions.permission))
                .where(SystemRolePermissions.system_roles_id == role_id)
            )
            result = await self.db.execute(stmt)
            role_permissions = result.scalars().all()
            return [rp.permission.name for rp in role_permissions if rp.permission]
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SystemRoleRepo.get_role_permissions: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_user_role(
        self,
        user_id: UUID,
        system_roles_id: UUID,
    ) -> UserRole | None:
        try:
            stmt = select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.system_roles_id == system_roles_id,
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SystemRoleRepo.get_user_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def assign_user_role(self, user_role: UserRole) -> UserRole:
        try:
            existing = await self.get_user_role(
                user_id=user_role.user_id,
                system_roles_id=user_role.system_roles_id,
            )
            if existing is not None:
                return existing
            self.db.add(user_role)
            await self.db.commit()
            await self.db.refresh(user_role)
            return user_role
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SystemRoleRepo.assign_user_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_system_role(self, user_role: UserRole) -> UserRole:
        try:
            self.db.add(user_role)
            await self.db.flush()
            await self.db.refresh(user_role)
            return user_role
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SystemRoleRepo.create_system_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
