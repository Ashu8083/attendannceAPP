from typing import List
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models import DepartmentModel, Team
from app.schemas.team_schema import TeamSearchFilter, UpdateTeam


class TeamRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, team: Team) -> Team:
        try:
            self.db.add(team)
            await self.db.commit()
            await self.db.refresh(team)
            return team
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TeamRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(self, team: Team, team_update: UpdateTeam) -> Team:
        try:
            updated_data = team_update.model_dump(exclude_unset=True)
            for key, value in updated_data.items():
                setattr(team, key, value)
            self.db.add(team)
            await self.db.commit()
            await self.db.refresh(team)
            return team
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TeamRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_team_by_id(
        self,
        team_id: UUID,
        organisation_id: UUID | None = None,
    ) -> Team | None:
        try:
            stmt = select(Team).where(Team.id == team_id)
            if organisation_id is not None:
                stmt = stmt.join(
                    DepartmentModel,
                    Team.department_id == DepartmentModel.id,
                ).where(DepartmentModel.organisation_id == organisation_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TeamRepo.get_team_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def search_team_by_filter(
        self,
        team: TeamSearchFilter,
        organisation_id: UUID,
        branch_id: UUID | None = None,
    ) -> List[Team]:
        try:
            stmt = (
                select(Team)
                .join(DepartmentModel, Team.department_id == DepartmentModel.id)
                .where(DepartmentModel.organisation_id == organisation_id)
            )

            if branch_id is not None:
                stmt = stmt.where(
                    or_(
                        Team.branch_id == branch_id,
                        DepartmentModel.branch_id == branch_id,
                    )
                )

            if team.department_id:
                stmt = stmt.where(Team.department_id == team.department_id)

            if team.branch_id:
                stmt = stmt.where(Team.branch_id == team.branch_id)

            if team.name:
                stmt = stmt.where(Team.name.ilike(f"%{team.name}%"))

            if team.is_activated is not None:
                stmt = stmt.where(Team.is_activated == team.is_activated)

            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in TeamRepo.search_team_by_filter: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def department_belongs_to_organisation(
        self,
        department_id: int,
        organisation_id: UUID,
    ) -> bool:
        try:
            stmt = select(DepartmentModel.id).where(
                DepartmentModel.id == department_id,
                DepartmentModel.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none() is not None
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in TeamRepo.department_belongs_to_organisation: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
