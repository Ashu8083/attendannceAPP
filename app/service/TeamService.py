import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.models.team_model import Team
from app.repo.team_repo import TeamRepo
from app.schemas.team_schema import CreateTeam, TeamSearchFilter, UpdateTeam


class TeamService:
    def __init__(self, repo: TeamRepo, db: AsyncSession):
        self.repo = repo
        self.db = db

    async def create_team_service(self, data: CreateTeam) -> Team:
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
        except Exception as e:
            logger.error(e)
            raise

    async def get_team_by_id(self, team_id: uuid.UUID) -> Team | None:
        return await self.repo.get_team_by_id(team_id)

    async def get_team_by_search_filter(
        self,
        data: TeamSearchFilter,
        organisation_id: uuid.UUID,
        branch_id: uuid.UUID | None = None,
    ):
        return await self.repo.search_team_by_filter(data, organisation_id, branch_id)

    async def update_team_service(self, team_id: uuid.UUID, data: UpdateTeam) -> Team:
        team = await self.repo.get_team_by_id(team_id)
        if team is None:
            raise ValueError("Team not found")
        try:
            return await self.repo.update(team, data)
        except Exception as e:
            logger.error(e)
            raise
