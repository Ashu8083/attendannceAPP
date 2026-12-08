from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.permission_model import Permission


class PermissionRepo:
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
                "Internal repository error in PermissionRepo.create_permission: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_by_name(self, name: str) -> Permission | None:
        try:
            stmt = select(Permission).where(Permission.name == name)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PermissionRepo.get_by_name: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_by_id(self, permission_id: UUID) -> Permission | None:
        try:
            stmt = select(Permission).where(Permission.id == permission_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PermissionRepo.get_by_id: %s",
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
                "Internal repository error in PermissionRepo.get_all_permissions: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
