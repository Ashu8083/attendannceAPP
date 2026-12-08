from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.employee_face_model import EmployeeFaceModel


class EmployeeFaceRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, face_record: EmployeeFaceModel) -> EmployeeFaceModel:
        try:
            self.db.add(face_record)
            await self.db.commit()
            await self.db.refresh(face_record)
            return face_record
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeFaceRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(self, face_record: EmployeeFaceModel) -> EmployeeFaceModel:
        try:
            self.db.add(face_record)
            await self.db.commit()
            await self.db.refresh(face_record)
            return face_record
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeFaceRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_employee_id(self, employee_id: UUID) -> EmployeeFaceModel | None:
        try:
            stmt = select(EmployeeFaceModel).where(
                EmployeeFaceModel.employee_id == employee_id
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeFaceRepo.get_by_employee_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_embedding_by_employee_id(
        self,
        employee_id: UUID,
    ) -> List[float] | None:
        try:
            stmt = select(EmployeeFaceModel.embedding).where(
                EmployeeFaceModel.employee_id == employee_id
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeFaceRepo.get_embedding_by_employee_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
