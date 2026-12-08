from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.enums.departement_status import DepartmentStatusEnum
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.department_model import DepartmentModel
from app.schemas.department_schema import DepartmentUpdate


class DepartmentRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, department: DepartmentModel) -> DepartmentModel:
        try:
            self.db.add(department)
            await self.db.commit()
            await self.db.refresh(department)
            return department
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(
        self,
        department: DepartmentModel,
        update_data: DepartmentUpdate,
    ) -> DepartmentModel:
        try:
            for field, value in update_data.model_dump(exclude_unset=True).items():
                setattr(department, field, value)
            self.db.add(department)
            await self.db.commit()
            await self.db.refresh(department)
            return department
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_status(
        self,
        department: DepartmentModel,
        status: DepartmentStatusEnum,
    ) -> DepartmentModel:
        try:
            department.department_status = status
            self.db.add(department)
            await self.db.commit()
            await self.db.refresh(department)
            return department
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.update_status: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete(self, department: DepartmentModel) -> None:
        try:
            await self.db.delete(department)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.delete: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_all(self, organisation_id: UUID) -> List[DepartmentModel]:
        try:
            stmt = select(DepartmentModel).where(
                DepartmentModel.organisation_id == organisation_id
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.get_all: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_name(
        self,
        department_name: str,
        organisation_id: UUID,
    ) -> DepartmentModel | None:
        try:
            stmt = select(DepartmentModel).where(
                DepartmentModel.name == department_name,
                DepartmentModel.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.get_by_name: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_id_by_name(
        self,
        organisation_id: UUID,
        department_name: str,
    ) -> int | None:
        try:
            stmt = select(DepartmentModel.id).where(
                DepartmentModel.name == department_name,
                DepartmentModel.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.get_id_by_name: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_id(self, department_id: int) -> DepartmentModel | None:
        try:
            stmt = select(DepartmentModel).where(DepartmentModel.id == department_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in DepartmentRepo.get_by_id: %s", exc)
            raise DatabaseInternalError() from exc
