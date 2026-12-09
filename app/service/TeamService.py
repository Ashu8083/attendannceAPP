import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.models.team_model import Team
from app.repo.team_repo import TeamRepo
from app.schemas.team_schema import CreateTeam, TeamSearchFilter, UpdateTeam


class TeamService:
    def __init__(self, repo: TeamRepo, db: AsyncSession):
        self.repo = repo
        self.db = db

    async def create_team_service(
        self,
        data: CreateTeam,
        organisation_id: uuid.UUID | None = None,
    ) -> Team:
        if organisation_id is not None:
            dept_valid = await self.repo.department_belongs_to_organisation(
                department_id=data.department_id,
                organisation_id=organisation_id,
            )
            if not dept_valid:
                raise AppException(
                    message="Department not found in your organisation",
                    status_code=404,
                    error_code="DEPARTMENT_NOT_FOUND",
                )

        team_model = Team(
            name=data.name,
            department_id=data.department_id,
            branch_id=data.branch_id,
            team_head=data.team_head,
            description=data.description,
            is_activated=data.is_activated,
        )
        try:
            return await self.repo.create(team_model)
        except AppException:
            raise
        except Exception as e:
            logger.error(e)
            raise

    async def get_team_by_id(
        self,
        team_id: uuid.UUID,
        organisation_id: uuid.UUID | None = None,
    ) -> Team:
        team = await self.repo.get_team_by_id(team_id, organisation_id=organisation_id)
        if team is None:
            raise AppException(
                message="Team not found",
                status_code=404,
                error_code="TEAM_NOT_FOUND",
            )
        return team

    async def get_team_by_search_filter(
        self,
        data: TeamSearchFilter,
        organisation_id: uuid.UUID,
        branch_id: uuid.UUID | None = None,
    ):
        return await self.repo.search_team_by_filter(data, organisation_id, branch_id)

    async def update_team_service(
        self,
        team_id: uuid.UUID,
        data: UpdateTeam,
        organisation_id: uuid.UUID | None = None,
    ) -> Team:
        team = await self.repo.get_team_by_id(team_id, organisation_id=organisation_id)
        if team is None:
            raise AppException(
                message="Team not found",
                status_code=404,
                error_code="TEAM_NOT_FOUND",
            )
        try:
            return await self.repo.update(team, data)
        except AppException:
            raise
        except Exception as e:
            logger.error(e)
            raise
