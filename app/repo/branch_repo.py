from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.branches import Branch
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

    async def update_branch(self, branch: Branch, branch_update: UpdateBranch) -> Branch:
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

    async def get_branch_by_filter(self, branch: SearchFilters) -> List[Branch]:
        try:
            stmt = select(Branch)

            if branch.organisation_id:
                stmt = stmt.where(Branch.organisation_id == branch.organisation_id)
            if branch.branch_name:
                stmt = stmt.where(Branch.branch_name == branch.branch_name)
            if branch.status:
                stmt = stmt.where(Branch.status == branch.status)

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

    async def get_branch_by_id(self, branch_id: UUID) -> Branch | None:
        try:
            stmt = select(Branch).where(Branch.id == branch_id)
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
