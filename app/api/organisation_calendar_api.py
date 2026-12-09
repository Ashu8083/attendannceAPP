import uuid

from fastapi import APIRouter, Depends, Request, status

from app.auth.permission_check import PermissionChecker
from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_organisation_calendar_service
from app.exceptions.custom_exception import PermissionDenied
from app.schemas.organisation_calendar import (
    HolidayCreate,
    HolidayQuery,
    HolidayResponse,
    HolidayUpdate,
    OrganisationCalendarCreate,
    OrganisationCalendarResponse,
    OrganisationCalendarUpdate,
    OrganisationWorkScheduleCreate,
    OrganisationWorkScheduleResponse,
    OrganisationWorkScheduleUpdate,
)
from app.service.organisation_calender import OrganisationCalendarService

router = APIRouter(
    prefix="/organisation-calendar",
    tags=["Organisation Calendar"],
)


def _resolve_org_scope(
    request: Request,
    path_organisation_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    auth = request.state.auth
    if auth.system_role == "SYSTEM":
        return path_organisation_id
    if auth.organisation_id is None:
        raise PermissionDenied()
    if path_organisation_id is not None and path_organisation_id != auth.organisation_id:
        raise PermissionDenied()
    return auth.organisation_id


@router.post(
    "/{organisation_id}",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def create_calendar(
    request: Request,
    organisation_id: uuid.UUID,
    data: OrganisationCalendarCreate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    scoped_org_id = _resolve_org_scope(request, organisation_id)
    organisation_calendar = await service.create_calendar(
        organisation_id=scoped_org_id or organisation_id,
        data=data,
    )
    return CommonJSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=OrganisationCalendarResponse.model_validate(organisation_calendar),
    )


@router.get(
    "/{organisation_id}",
    response_model=OrganisationCalendarResponse,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_calendar(
    request: Request,
    organisation_id: uuid.UUID,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    scoped_org_id = _resolve_org_scope(request, organisation_id)
    return await service.get_calendar(scoped_org_id or organisation_id)


@router.patch(
    "/{organisation_id}",
    response_model=OrganisationCalendarResponse,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def update_calendar(
    request: Request,
    organisation_id: uuid.UUID,
    data: OrganisationCalendarUpdate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    scoped_org_id = _resolve_org_scope(request, organisation_id)
    return await service.update_calendar(
        organisation_id=scoped_org_id or organisation_id,
        data=data,
    )


@router.post(
    "/{calendar_id}/holidays",
    status_code=status.HTTP_201_CREATED,
    response_model=HolidayResponse,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def create_holiday(
    request: Request,
    calendar_id: uuid.UUID,
    data: HolidayCreate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.create_holiday(
        calendar_id=calendar_id,
        data=data,
        organisation_id=_resolve_org_scope(request),
    )


@router.get(
    "/{organisation_id}/holidays",
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_holidays(
    request: Request,
    organisation_id: uuid.UUID,
    query: HolidayQuery = Depends(),
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    scoped_org_id = _resolve_org_scope(request, organisation_id)
    holidays, total = await service.get_holidays(
        query=query,
        organisation_id=scoped_org_id or organisation_id,
    )
    return {
        "items": [HolidayResponse.model_validate(item) for item in holidays],
        "total": total,
        "page": query.page,
        "limit": query.limit,
    }


@router.patch(
    "/holidays/{holiday_id}",
    response_model=HolidayResponse,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def update_holiday(
    request: Request,
    holiday_id: uuid.UUID,
    data: HolidayUpdate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.update_holiday(
        holiday_id=holiday_id,
        data=data,
        organisation_id=_resolve_org_scope(request),
    )


@router.post(
    "/{calendar_id}/work-schedule",
    status_code=status.HTTP_201_CREATED,
    response_model=OrganisationWorkScheduleResponse,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def create_work_schedule(
    request: Request,
    calendar_id: uuid.UUID,
    data: OrganisationWorkScheduleCreate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.create_work_schedule(
        calendar_id=calendar_id,
        data=data,
        organisation_id=_resolve_org_scope(request),
    )


@router.get(
    "/{organisation_id}/work-schedule",
    response_model=list[OrganisationWorkScheduleResponse],
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_work_schedule(
    request: Request,
    organisation_id: uuid.UUID,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    scoped_org_id = _resolve_org_scope(request, organisation_id)
    return await service.get_work_schedule(scoped_org_id or organisation_id)


@router.patch(
    "/work-schedule/{work_schedule_id}",
    response_model=OrganisationWorkScheduleResponse,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def update_work_schedule(
    request: Request,
    work_schedule_id: uuid.UUID,
    data: OrganisationWorkScheduleUpdate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.update_work_schedule(
        work_schedule_id=work_schedule_id,
        data=data,
        organisation_id=_resolve_org_scope(request),
    )
