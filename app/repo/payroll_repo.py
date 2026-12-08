from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.payroll_model import PayRoll
from app.schemas.payroll_schema import PayrollUpdateSchema


class PayrollRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_payroll_row(self, record: PayRoll) -> PayRoll:
        try:
            self.db.add(record)
            await self.db.commit()
            await self.db.refresh(record)
            return record
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PayrollRepo.create_payroll_row: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_payroll_row(self, payroll_id: UUID) -> PayRoll | None:
        try:
            stmt = select(PayRoll).where(PayRoll.id == payroll_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PayrollRepo.get_payroll_row: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_payroll_by_branchID(self, branch_id: UUID) -> List[PayRoll]:
        try:
            stmt = select(PayRoll).where(PayRoll.organisation_branch_id == branch_id)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PayrollRepo.get_payroll_by_branchID: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def update_payroll_row(
        self,
        record: PayRoll,
        update_schema: PayrollUpdateSchema,
    ) -> PayRoll:
        try:
            for field, value in update_schema.model_dump(exclude_unset=True).items():
                setattr(record, field, value)
            self.db.add(record)
            await self.db.commit()
            await self.db.refresh(record)
            return record
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PayrollRepo.update_payroll_row: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
