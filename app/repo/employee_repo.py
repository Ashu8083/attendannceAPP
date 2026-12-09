from typing import List
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.logging_config import logger
from app.enums.employee_status import EmployeeStatus
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models import DepartmentModel, Employee, EmployeeDetails, EmployeeRoles, User
from app.schemas.employee_schema import EmployeeDetailsUpdate as LegacyEmployeeDetailsUpdate
from app.schemas.employee_schema_update import (
    EmployeeDetailsUpdate,
    EmployeeSearchFilter,
    EmployeeUpdate,
)


class EmployeeRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _employee_options(self):
        return (
            joinedload(Employee.organisation),
            joinedload(Employee.branch),
            joinedload(Employee.employee_details),
            joinedload(Employee.user),
        )

    async def generate_employee_code(self, organisation_id: UUID) -> str:
        try:
            stmt = select(Employee.employee_code).where(
                Employee.organisation_id == organisation_id
            )
            result = await self.db.execute(stmt)
            codes = result.scalars().all()
            max_num = 0
            for code in codes:
                if code and code.startswith("EMP") and code[3:].isdigit():
                    max_num = max(max_num, int(code[3:]))
            return f"EMP{max_num + 1:03d}"
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.generate_employee_code: %s", exc)
            raise DatabaseInternalError() from exc

    async def create_employee(self, employee: Employee) -> Employee:
        try:
            self.db.add(employee)
            await self.db.flush()
            await self.db.refresh(employee)
            return employee
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.create_employee: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_employee(self, employee: Employee, data: EmployeeUpdate) -> Employee:
        try:
            for field, value in data.model_dump(exclude_unset=True).items():
                setattr(employee, field, value)
            self.db.add(employee)
            await self.db.commit()
            await self.db.refresh(employee)
            return employee
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.update_employee: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_employee_status(
        self,
        employee: Employee,
        employee_status: EmployeeStatus,
    ) -> Employee:
        try:
            employee.employee_status = employee_status
            self.db.add(employee)
            await self.db.commit()
            await self.db.refresh(employee)
            return employee
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.update_employee_status: %s", exc)
            raise DatabaseInternalError() from exc

    async def create_employee_details(
        self,
        employee_details: EmployeeDetails,
    ) -> EmployeeDetails:
        try:
            self.db.add(employee_details)
            await self.db.flush()
            await self.db.refresh(employee_details)
            return employee_details
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.create_employee_details: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_employee_details(
        self,
        employee_details: EmployeeDetails,
        details_update: EmployeeDetailsUpdate | LegacyEmployeeDetailsUpdate,
    ) -> EmployeeDetails:
        try:
            for field, value in details_update.model_dump(exclude_unset=True).items():
                setattr(employee_details, field, value)
            self.db.add(employee_details)
            await self.db.commit()
            await self.db.refresh(employee_details)
            return employee_details
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.update_employee_details: %s", exc)
            raise DatabaseInternalError() from exc

    async def employee_search_filter(
        self,
        employee_search: EmployeeSearchFilter,
        organisation_id: UUID,
    ) -> List[Employee]:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .where(Employee.organisation_id == organisation_id)
            )

            if employee_search.full_name:
                stmt = stmt.join(Employee.user).where(
                    User.full_name.ilike(f"%{employee_search.full_name}%")
                )

            if employee_search.department_id:
                stmt = stmt.where(Employee.department_id == employee_search.department_id)

            if employee_search.team_id:
                stmt = stmt.where(Employee.team_id == employee_search.team_id)

            if employee_search.organisation_branch_id:
                stmt = stmt.where(
                    Employee.organisation_branch_id == employee_search.organisation_branch_id
                )

            if employee_search.supervisor:
                stmt = stmt.where(Employee.supervisor == employee_search.supervisor)

            if employee_search.employee_code:
                stmt = stmt.where(Employee.employee_code == employee_search.employee_code)

            result = await self.db.execute(stmt)
            return list(result.unique().scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.employee_search_filter: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_by_id(self, employee_id: UUID) -> Employee | None:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .where(Employee.id == employee_id)
            )
            result = await self.db.execute(stmt)
            return result.unique().scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def check_employee_exit(self, employee_id: UUID) -> UUID | None:
        try:
            stmt = select(Employee.id).where(Employee.id == employee_id)
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.check_employee_exit: %s", exc)
            raise DatabaseInternalError() from exc

    async def check_existing_employee(
        self,
        employee_code: str,
        organisation_id: UUID,
    ) -> UUID | None:
        try:
            stmt = select(Employee.id).where(
                Employee.employee_code == employee_code,
                Employee.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.check_existing_employee: %s", exc)
            raise DatabaseInternalError() from exc

    async def check_employee_exist_by_employee_id(
        self,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> UUID | None:
        try:
            stmt = select(Employee.id).where(
                Employee.id == employee_id,
                Employee.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeRepo.check_employee_exist_by_employee_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_employee_by_employee_id(
        self,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> Employee | None:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .where(
                    Employee.id == employee_id,
                    Employee.organisation_id == organisation_id,
                )
            )
            result = await self.db.execute(stmt)
            return result.unique().scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_by_employee_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_by_employee_code(
        self,
        organisation_id: UUID,
        employee_code: str,
    ) -> Employee | None:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .where(
                    Employee.organisation_id == organisation_id,
                    Employee.employee_code == employee_code,
                    Employee.employee_status == EmployeeStatus.ACTIVE,
                )
            )
            result = await self.db.execute(stmt)
            return result.unique().scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_by_employee_code: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_by_name(
        self,
        employee_name: str,
        organisation_id: UUID | None = None,
    ) -> List[Employee]:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .join(Employee.employee_details)
                .where(EmployeeDetails.full_name.ilike(f"%{employee_name}%"))
            )
            if organisation_id is not None:
                stmt = stmt.where(Employee.organisation_id == organisation_id)
            result = await self.db.execute(stmt)
            return list(result.unique().scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_by_name: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_by_department_name(
        self,
        department_name: str,
        organisation_id: UUID,
    ) -> List[Employee]:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .join(DepartmentModel, Employee.department_id == DepartmentModel.id)
                .where(
                    DepartmentModel.name == department_name,
                    Employee.organisation_id == organisation_id,
                )
            )
            result = await self.db.execute(stmt)
            return list(result.unique().scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_by_department_name: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_all_employee(self, organisation_id: UUID) -> List[Employee]:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .where(Employee.organisation_id == organisation_id)
            )
            result = await self.db.execute(stmt)
            return list(result.unique().scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_all_employee: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_id(
        self,
        organisation_id: UUID,
        employee_code: str,
    ) -> UUID | None:
        try:
            stmt = select(Employee.id).where(
                Employee.organisation_id == organisation_id,
                Employee.employee_code == employee_code,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_by_user_id(self, user_id: UUID) -> Employee | None:
        try:
            stmt = (
                select(Employee)
                .options(*self._employee_options())
                .where(Employee.user_id == user_id)
            )
            result = await self.db.execute(stmt)
            return result.unique().scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_by_user_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_profile_image(self, employee_id: UUID) -> str | None:
        try:
            stmt = select(EmployeeDetails.employee_profile_image).where(
                EmployeeDetails.employee_id == employee_id
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.get_employee_profile_image: %s", exc)
            raise DatabaseInternalError() from exc

    async def assign_employee_role(self, employee_role: EmployeeRoles) -> EmployeeRoles:
        try:
            existing_stmt = select(EmployeeRoles).where(
                EmployeeRoles.employee_id == employee_role.employee_id,
                EmployeeRoles.organisation_roles_id == employee_role.organisation_roles_id,
            )
            existing_result = await self.db.execute(existing_stmt)
            existing = existing_result.scalars().first()
            if existing is not None:
                return existing

            self.db.add(employee_role)
            await self.db.commit()
            await self.db.refresh(employee_role)
            return employee_role
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.assign_employee_role: %s", exc)
            raise DatabaseInternalError() from exc

    async def remove_employee_roles(self, employee_id: UUID) -> None:
        try:
            stmt = delete(EmployeeRoles).where(EmployeeRoles.employee_id == employee_id)
            await self.db.execute(stmt)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in EmployeeRepo.remove_employee_roles: %s", exc)
            raise DatabaseInternalError() from exc

    async def remove_specific_employee_roles(
        self,
        employee_id: UUID,
        role_ids: List[UUID],
    ) -> None:
        if not role_ids:
            return
        try:
            stmt = delete(EmployeeRoles).where(
                EmployeeRoles.employee_id == employee_id,
                EmployeeRoles.organisation_roles_id.in_(role_ids),
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in EmployeeRepo.remove_specific_employee_roles: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
