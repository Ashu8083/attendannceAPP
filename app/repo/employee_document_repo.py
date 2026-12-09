from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.employee_documents_model import EmployeeDocuments
from app.models.employee_models import Employee


class EmployeeDocumentRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_employee_id(self, employee_id: UUID) -> EmployeeDocuments | None:
        try:
            stmt = select(EmployeeDocuments).where(
                EmployeeDocuments.employee_id == employee_id
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeDocumentRepo.get_by_employee_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_by_employee_and_organisation(
        self,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> EmployeeDocuments | None:
        try:
            stmt = (
                select(EmployeeDocuments)
                .options(selectinload(EmployeeDocuments.employee))
                .join(Employee, Employee.id == EmployeeDocuments.employee_id)
                .where(
                    EmployeeDocuments.employee_id == employee_id,
                    Employee.organisation_id == organisation_id,
                )
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeDocumentRepo.get_by_employee_and_organisation: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def save(self, document: EmployeeDocuments) -> EmployeeDocuments:
        try:
            self.db.add(document)
            await self.db.commit()
            await self.db.refresh(document)
            return document
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeDocumentRepo.save: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def delete(self, document: EmployeeDocuments) -> None:
        try:
            await self.db.delete(document)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeDocumentRepo.delete: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
