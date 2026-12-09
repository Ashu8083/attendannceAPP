from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.employee_salary_stucture_model import EmployeeSalaryStructure
from app.schemas.employee_salary_structure_schema import EmployeeSalaryStructureUpdate


class EmployeeSalaryRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_employee_salary_structure(
        self,
        model: EmployeeSalaryStructure,
    ) -> EmployeeSalaryStructure:
        try:
            self.db.add(model)
            await self.db.commit()
            await self.db.refresh(model)
            return model
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeSalaryRepo.create_employee_salary_structure: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def update_payroll_roll(
        self,
        schema: EmployeeSalaryStructureUpdate,
        model: EmployeeSalaryStructure,
    ) -> EmployeeSalaryStructure:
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
            logger.exception(
                "Internal repository error in EmployeeSalaryRepo.update_payroll_roll: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_employee_salary_roll(
        self,
        employee_id: UUID,
    ) -> EmployeeSalaryStructure | None:
        try:
            stmt = select(EmployeeSalaryStructure).where(
                EmployeeSalaryStructure.employee_id == employee_id
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeSalaryRepo.get_employee_salary_roll: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_by_id(self, structure_id: UUID) -> EmployeeSalaryStructure | None:
        try:
            stmt = select(EmployeeSalaryStructure).where(
                EmployeeSalaryStructure.id == structure_id
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeSalaryRepo.get_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def toggle_status(
        self,
        model: EmployeeSalaryStructure,
    ) -> EmployeeSalaryStructure:
        try:
            model.is_active = not model.is_active
            self.db.add(model)
            await self.db.commit()
            await self.db.refresh(model)
            return model
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeSalaryRepo.toggle_status: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
