from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.branches import Branch
from app.models.shift_model import Shift


class ShiftRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, shift: Shift) -> Shift:
        try:
            self.db.add(shift)
            await self.db.commit()
            await self.db.refresh(shift)
            return shift
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in ShiftRepository.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_id(
        self,
        shift_id: int,
        organisation_id: UUID | None = None,
    ) -> Shift | None:
        try:
            stmt = select(Shift).where(Shift.id == shift_id)
            if organisation_id is not None:
                stmt = stmt.where(Shift.organisation_id == organisation_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in ShiftRepository.get_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def branch_belongs_to_organisation(
        self,
        branch_id: UUID,
        organisation_id: UUID,
    ) -> bool:
        try:
            stmt = select(Branch.id).where(
                Branch.id == branch_id,
                Branch.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none() is not None
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in ShiftRepository.branch_belongs_to_organisation: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_all(self) -> List[Shift]:
        try:
            stmt = select(Shift)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in ShiftRepository.get_all: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_organisation(self, organisation_id: UUID) -> List[Shift]:
        try:
            stmt = select(Shift).where(Shift.organisation_id == organisation_id)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in ShiftRepository.get_by_organisation: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def update(self, shift: Shift) -> Shift:
        try:
            self.db.add(shift)
            await self.db.commit()
            await self.db.refresh(shift)
            return shift
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in ShiftRepository.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete(self, shift: Shift) -> None:
        try:
            await self.db.delete(shift)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in ShiftRepository.delete: %s", exc)
            raise DatabaseInternalError() from exc
