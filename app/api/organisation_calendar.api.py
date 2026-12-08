import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_organisation_calendar_service
from app.schemas.organisation_calendar import (
    HolidayCreate,
    HolidayQuery,
    HolidayUpdate,
    OrganisationCalendarCreate,
    OrganisationCalendarUpdate,
    OrganisationWorkScheduleCreate,
    OrganisationWorkScheduleUpdate,
)
from app.service.organisation_calender import OrganisationCalendarService

router = APIRouter(
    prefix="/organisation-calendar",
    tags=["Organisation Calendar"],
)


@router.post(
    "/{organisation_id}",
    status_code=status.HTTP_201_CREATED,
)
async def create_calendar(
    organisation_id: uuid.UUID,
    data: OrganisationCalendarCreate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    organisation_calendar = await service.create_calendar(
        organisation_id=organisation_id,
        data=data,
    )
    return CommonJSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=organisation_calendar,
    )


@router.get("/{organisation_id}")
async def get_calendar(
    organisation_id: uuid.UUID,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    try:
        return await service.get_calendar(organisation_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/{organisation_id}")
async def update_calendar(
    organisation_id: uuid.UUID,
    data: OrganisationCalendarUpdate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    try:
        return await service.update_calendar(organisation_id=organisation_id, data=data)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/{calendar_id}/holidays",
    status_code=status.HTTP_201_CREATED,
)
async def create_holiday(
    calendar_id: uuid.UUID,
    data: HolidayCreate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.create_holiday(calendar_id=calendar_id, data=data)


@router.get("/{organisation_id}/holidays")
async def get_holidays(
    organisation_id: uuid.UUID,
    query: HolidayQuery = Depends(),
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.get_holidays(query=query, organisation_id=organisation_id)


@router.patch("/holidays/{holiday_id}")
async def update_holiday(
    holiday_id: uuid.UUID,
    data: HolidayUpdate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    try:
        return await service.update_holiday(holiday_id=holiday_id, data=data)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/{calendar_id}/work-schedule",
    status_code=status.HTTP_201_CREATED,
)
async def create_work_schedule(
    calendar_id: uuid.UUID,
    data: OrganisationWorkScheduleCreate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.create_work_schedule(calendar_id=calendar_id, data=data)


@router.get("/{organisation_id}/work-schedule")
async def get_work_schedule(
    organisation_id: uuid.UUID,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    return await service.get_work_schedule(organisation_id)


@router.patch("/work-schedule/{work_schedule_id}")
async def update_work_schedule(
    work_schedule_id: uuid.UUID,
    data: OrganisationWorkScheduleUpdate,
    service: OrganisationCalendarService = Depends(get_organisation_calendar_service),
):
    try:
        return await service.update_work_schedule(
            work_schedule_id=work_schedule_id,
            data=data,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
