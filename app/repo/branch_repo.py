from typing import List
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.enums.employee_status import EmployeeStatus
from app.enums.organissation_status_enums import OrganizationStatus
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.branches import Branch
from app.models.department_model import DepartmentModel
from app.models.employee_models import Employee
from app.models.shift_model import Shift
from app.models.team_model import Team
from app.schemas.branch_schema import SearchFilters, UpdateBranch


class BranchRepo:
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session

    async def create_branch(self, branch: Branch) -> Branch:
        try:
            self.db_session.add(branch)
            await self.db_session.commit()
            await self.db_session.refresh(branch)
            return branch
        except AppException:
            raise
        except Exception as exc:
            await self.db_session.rollback()
            logger.exception("Internal repository error in BranchRepo.create_branch: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_branch(self, branch: Branch, branch_update: UpdateBranch | BaseModel) -> Branch:
        try:
            for field, value in branch_update.model_dump(exclude_unset=True).items():
                setattr(branch, field, value)
            self.db_session.add(branch)
            await self.db_session.commit()
            await self.db_session.refresh(branch)
            return branch
        except AppException:
            raise
        except Exception as exc:
            await self.db_session.rollback()
            logger.exception("Internal repository error in BranchRepo.update_branch: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_branch_status(self, branch: Branch, status: OrganizationStatus) -> Branch:
        try:
            branch.status = status
            self.db_session.add(branch)
            await self.db_session.commit()
            await self.db_session.refresh(branch)
            return branch
        except AppException:
            raise
        except Exception as exc:
            await self.db_session.rollback()
            logger.exception(
                "Internal repository error in BranchRepo.update_branch_status: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_branch_by_filter(self, branch: SearchFilters) -> List[Branch]:
        try:
            stmt = select(Branch)

            if branch.organisation_id is not None:
                stmt = stmt.where(Branch.organisation_id == branch.organisation_id)
            if branch.branch_name:
                stmt = stmt.where(Branch.branch_name.ilike(f"%{branch.branch_name}%"))
            if branch.city:
                stmt = stmt.where(Branch.city.ilike(f"%{branch.city}%"))
            if branch.state:
                stmt = stmt.where(Branch.state.ilike(f"%{branch.state}%"))
            if branch.is_verified is not None:
                stmt = stmt.where(Branch.is_verified == branch.is_verified)
            if branch.status is not None:
                stmt = stmt.where(Branch.status == branch.status)

            stmt = stmt.order_by(Branch.branch_name.asc())
            result = await self.db_session.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db_session.rollback()
            logger.exception(
                "Internal repository error in BranchRepo.get_branch_by_filter: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_branch_by_name(
        self,
        branch_name: str,
        organisation_id: UUID,
    ) -> Branch | None:
        try:
            stmt = select(Branch).where(
                func.lower(Branch.branch_name) == branch_name.strip().lower(),
                Branch.organisation_id == organisation_id,
            )
            result = await self.db_session.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db_session.rollback()
            logger.exception(
                "Internal repository error in BranchRepo.get_branch_by_name: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_branch_by_id(
        self,
        branch_id: UUID,
        organisation_id: UUID | None = None,
    ) -> Branch | None:
        try:
            stmt = select(Branch).where(Branch.id == branch_id)
            if organisation_id is not None:
                stmt = stmt.where(Branch.organisation_id == organisation_id)
            result = await self.db_session.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db_session.rollback()
            logger.exception(
                "Internal repository error in BranchRepo.get_branch_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_branch_overview_counts(self, branch_id: UUID) -> dict[str, int]:
        try:
            total_employees = (
                await self.db_session.execute(
                    select(func.count(Employee.id)).where(
                        Employee.organisation_branch_id == branch_id
                    )
                )
            ).scalar_one() or 0
            active_employees = (
                await self.db_session.execute(
                    select(func.count(Employee.id)).where(
                        Employee.organisation_branch_id == branch_id,
                        Employee.employee_status == EmployeeStatus.ACTIVE,
                    )
                )
            ).scalar_one() or 0
            total_departments = (
                await self.db_session.execute(
                    select(func.count(DepartmentModel.id)).where(
                        DepartmentModel.branch_id == branch_id
                    )
                )
            ).scalar_one() or 0
            total_teams = (
                await self.db_session.execute(
                    select(func.count(Team.id)).where(Team.branch_id == branch_id)
                )
            ).scalar_one() or 0
            total_shifts = (
                await self.db_session.execute(
                    select(func.count(Shift.id)).where(Shift.branch_id == branch_id)
                )
            ).scalar_one() or 0
            return {
                "total_employees": total_employees,
                "active_employees": active_employees,
                "total_departments": total_departments,
                "total_teams": total_teams,
                "total_shifts": total_shifts,
            }
        except AppException:
            raise
        except Exception as exc:
            await self.db_session.rollback()
            logger.exception(
                "Internal repository error in BranchRepo.get_branch_overview_counts: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
