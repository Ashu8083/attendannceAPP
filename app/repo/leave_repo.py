from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging_config import logger
from app.enums.leave_status import LeaveStatus
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models import DepartmentModel, Employee
from app.models.leave_record_model import LeaveRequest
from app.schemas.leave_request_schema import LeaveUpdate


class LeaveRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, leave_request: LeaveRequest) -> LeaveRequest:
        try:
            self.db.add(leave_request)
            await self.db.commit()
            await self.db.refresh(leave_request)
            return leave_request
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(
        self,
        leave_request: LeaveRequest,
        update_data: LeaveUpdate | None = None,
    ) -> LeaveRequest:
        try:
            if update_data is not None:
                for field, value in update_data.model_dump(exclude_unset=True).items():
                    setattr(leave_request, field, value)
            self.db.add(leave_request)
            await self.db.commit()
            await self.db.refresh(leave_request)
            return leave_request
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete(self, leave_request: LeaveRequest) -> None:
        try:
            await self.db.delete(leave_request)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.delete: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_id(self, leave_id: UUID) -> LeaveRequest | None:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(LeaveRequest.id == leave_id)
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.get_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_id_and_employee(
        self,
        leave_id: UUID,
        employee_id: UUID,
    ) -> LeaveRequest | None:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(
                    LeaveRequest.id == leave_id,
                    LeaveRequest.employee_id == employee_id,
                )
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.get_by_id_and_employee: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_all_by_organisation(self, organisation_id: UUID) -> List[LeaveRequest]:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(LeaveRequest.organization_id == organisation_id)
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.get_all_by_organisation: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_leaves(
        self,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> List[LeaveRequest]:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(
                    LeaveRequest.employee_id == employee_id,
                    LeaveRequest.organization_id == organisation_id,
                )
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.get_employee_leaves: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_pending_employee_leaves(
        self,
        organisation_id: UUID,
        employee_id: UUID,
    ) -> List[LeaveRequest]:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(
                    LeaveRequest.organization_id == organisation_id,
                    LeaveRequest.employee_id == employee_id,
                    LeaveRequest.status == LeaveStatus.PENDING,
                )
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.get_pending_employee_leaves: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_pending_leaves(self, organisation_id: UUID) -> List[LeaveRequest]:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(
                    LeaveRequest.organization_id == organisation_id,
                    LeaveRequest.status == LeaveStatus.PENDING,
                )
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.get_pending_leaves: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_approved_employee_leaves(
        self,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> List[LeaveRequest]:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(
                    LeaveRequest.employee_id == employee_id,
                    LeaveRequest.organization_id == organisation_id,
                    LeaveRequest.status == LeaveStatus.APPROVED,
                )
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in LeaveRepo.get_approved_employee_leaves: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_organisation_and_status(
        self,
        organisation_id: UUID,
        status: LeaveStatus,
        department_name: str | None = None,
        employee_code: str | None = None,
    ) -> List[LeaveRequest]:
        try:
            stmt = (
                select(LeaveRequest)
                .options(selectinload(LeaveRequest.employee))
                .where(
                    LeaveRequest.organization_id == organisation_id,
                    LeaveRequest.status == status,
                )
            )
            if department_name is not None or employee_code is not None:
                stmt = stmt.join(Employee, LeaveRequest.employee_id == Employee.id)
                if employee_code is not None:
                    stmt = stmt.where(Employee.employee_code == employee_code)
                if department_name is not None:
                    stmt = stmt.join(
                        DepartmentModel,
                        Employee.department_id == DepartmentModel.id,
                    ).where(DepartmentModel.name == department_name)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in LeaveRepo.get_by_organisation_and_status: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
