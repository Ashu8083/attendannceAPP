import uuid

from fastapi import APIRouter, Depends, Request

from app.auth.permission_check import PermissionChecker
from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_team_service
from app.exceptions.custom_exception import PermissionDenied
from app.schemas.team_schema import (
    CreateTeam,
    TeamResponse,
    TeamSearchFilter,
    UpdateTeam,
)
from app.service.TeamService import TeamService

team_router = APIRouter(
    prefix="/team",
    tags=["team"],
)


def _require_org_id(request: Request) -> uuid.UUID:
    org_id = request.state.auth.organisation_id
    if org_id is None:
        raise PermissionDenied()
    return org_id


@team_router.get(
    "/",
    tags=["team"],
    dependencies=[Depends(PermissionChecker("department.view", "ORGANISATION"))],
)
async def get_team(
    request: Request,
    team_id: uuid.UUID,
    service: TeamService = Depends(get_team_service),
):
    team = await service.get_team_by_id(
        team_id,
        organisation_id=_require_org_id(request),
    )
    return CommonJSONResponse(
        content=TeamResponse.model_validate(team),
        message=f"Team {team_id} found",
    )


@team_router.post(
    "/",
    tags=["team"],
    dependencies=[Depends(PermissionChecker("department", "ORGANISATION"))],
)
async def create_team(
    request: Request,
    data: CreateTeam,
    service: TeamService = Depends(get_team_service),
):
    team = await service.create_team_service(
        data,
        organisation_id=_require_org_id(request),
    )
    return CommonJSONResponse(
        content=TeamResponse.model_validate(team),
        status_code=201,
        message=f"Team {team.id} created",
    )


@team_router.put(
    "/",
    tags=["team"],
    dependencies=[Depends(PermissionChecker("department", "ORGANISATION"))],
)
async def update_team(
    request: Request,
    team_id: uuid.UUID,
    update_data: UpdateTeam,
    service: TeamService = Depends(get_team_service),
):
    team = await service.update_team_service(
        team_id,
        update_data,
        organisation_id=_require_org_id(request),
    )
    return CommonJSONResponse(
        content=TeamResponse.model_validate(team),
        message=f"Team {team_id} updated",
    )


@team_router.get(
    "/search",
    tags=["team"],
    dependencies=[Depends(PermissionChecker("department.view", "ORGANISATION"))],
)
async def get_team_filter_search(
    request: Request,
    search_filter: TeamSearchFilter = Depends(),
    service: TeamService = Depends(get_team_service),
):
    teams = await service.get_team_by_search_filter(
        search_filter,
        _require_org_id(request),
        search_filter.branch_id,
    )
    return CommonJSONResponse(
        content=[TeamResponse.model_validate(team) for team in teams],
        message="Teams fetched successfully",
    )
