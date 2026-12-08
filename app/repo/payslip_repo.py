from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.payslip_model import PaySlip
from app.schemas.payslip_schema import PaySlipUpdateSchema


class PayslipRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_payslip(self, model: PaySlip) -> PaySlip:
        try:
            self.db.add(model)
            await self.db.commit()
            await self.db.refresh(model)
            return model
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in PayslipRepo.create_payslip: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_payslip(self, schema: PaySlipUpdateSchema, model: PaySlip) -> PaySlip:
        try:
            for field, value in schema.model_dump(exclude_unset=True).items():
                setattr(model, field, value)
            self.db.add(model)
            await self.db.commit()
            await self.db.refresh(model)
            return model
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in PayslipRepo.update_payslip: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_payslip_by_id(self, payslip_id: UUID) -> PaySlip | None:
        try:
            stmt = select(PaySlip).where(PaySlip.id == payslip_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PayslipRepo.get_payslip_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_payslip_by_employee_id(self, employee_id: UUID) -> List[PaySlip]:
        try:
            stmt = select(PaySlip).where(PaySlip.employee_id == employee_id)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in PayslipRepo.get_payslip_by_employee_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
