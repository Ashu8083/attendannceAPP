import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions.exception import AppException
from app.models import Holidays, OrganisationCalendar, OrganisationWorkSchedule
from app.repo.organisation_calender_repo import OrganisationCalendarRepo
from app.schemas.organisation_calendar import (
    HolidayCreate,
    HolidayQuery,
    HolidayUpdate,
    OrganisationCalendarCreate,
    OrganisationCalendarUpdate,
    OrganisationWorkScheduleCreate,
    OrganisationWorkScheduleUpdate,
)


class OrganisationCalendarService:
    def __init__(self, db: AsyncSession, repo: OrganisationCalendarRepo):
        self.repo = repo
        self.db = db

    async def create_calendar(
        self,
        organisation_id: uuid.UUID,
        data: OrganisationCalendarCreate,
    ):
        if data.finance_year_start > data.finance_year_end:
            raise AppException(
                message="finance_year_start cannot be after finance_year_end",
                status_code=400,
                error_code="INVALID_CALENDAR_DATE_RANGE",
            )

        calendar = OrganisationCalendar(
            organisation_id=organisation_id,
            name=data.name,
            finance_year_start=data.finance_year_start,
            finance_year_end=data.finance_year_end,
            status=data.status,
        )
        return await self.repo.create_organisation_calendar(calendar)

    async def get_calendar(self, organisation_id: uuid.UUID):
        calendar = await self.repo.get_organisation_calendar_by_id(organisation_id)
        if not calendar:
            raise AppException(
                message="Organisation calendar not found",
                status_code=404,
                error_code="CALENDAR_NOT_FOUND",
            )
        return calendar

    async def update_calendar(
        self,
        organisation_id: uuid.UUID,
        data: OrganisationCalendarUpdate,
    ):
        calendar = await self.repo.get_organisation_calendar_by_id(organisation_id)
        if not calendar:
            raise AppException(
                message="Organisation calendar not found",
                status_code=404,
                error_code="CALENDAR_NOT_FOUND",
            )
        start = data.finance_year_start or calendar.finance_year_start
        end = data.finance_year_end or calendar.finance_year_end
        if start > end:
            raise AppException(
                message="finance_year_start cannot be after finance_year_end",
                status_code=400,
                error_code="INVALID_CALENDAR_DATE_RANGE",
            )
        return await self.repo.update_organisation_calendar(calendar, data)

    async def create_holiday(
        self,
        calendar_id: uuid.UUID,
        data: HolidayCreate,
        organisation_id: uuid.UUID | None = None,
    ):
        calendar = await self.repo.get_calendar_by_id(
            calendar_id=calendar_id,
            organisation_id=organisation_id,
        )
        if not calendar:
            raise AppException(
                message="Organisation calendar not found",
                status_code=404,
                error_code="CALENDAR_NOT_FOUND",
            )

        holiday = Holidays(
            organisation_calender_id=calendar_id,
            holidays_date=data.holidays_date,
            name=data.name,
            description=data.description,
            type_of_holiday=data.type_of_holiday,
            status=data.status,
        )
        return await self.repo.create_organisation_holiday_calendar(holiday)

    async def get_holidays(self, query: HolidayQuery, organisation_id: uuid.UUID):
        return await self.repo.get_holidays_by_month_and_year(
            year=query.year,
            month=query.month,
            page=query.page,
            limit=query.limit,
            organisation_id=organisation_id,
        )

    async def update_holiday(
        self,
        holiday_id: uuid.UUID,
        data: HolidayUpdate,
        organisation_id: uuid.UUID | None = None,
    ):
        holiday = await self.repo.get_holiday_by_id(
            holiday_id=holiday_id,
            organisation_id=organisation_id,
        )
        if not holiday:
            raise AppException(
                message="Holiday not found",
                status_code=404,
                error_code="HOLIDAY_NOT_FOUND",
            )
        return await self.repo.update_organisation_holiday_calendar(holiday, data)

    async def create_work_schedule(
        self,
        calendar_id: uuid.UUID,
        data: OrganisationWorkScheduleCreate,
        organisation_id: uuid.UUID | None = None,
    ):
        calendar = await self.repo.get_calendar_by_id(
            calendar_id=calendar_id,
            organisation_id=organisation_id,
        )
        if not calendar:
            raise AppException(
                message="Organisation calendar not found",
                status_code=404,
                error_code="CALENDAR_NOT_FOUND",
            )

        work_schedule = OrganisationWorkSchedule(
            calendar_id=calendar_id,
            day_of_week=data.day_of_week,
            is_working_day=data.is_working_day,
        )
        return await self.repo.create_organisation_work_schedule(work_schedule)

    async def get_work_schedule(self, organisation_id: uuid.UUID):
        return await self.repo.get_organisation_work_schedule_by_id(organisation_id)

    async def update_work_schedule(
        self,
        work_schedule_id: uuid.UUID,
        data: OrganisationWorkScheduleUpdate,
        organisation_id: uuid.UUID | None = None,
    ):
        work_schedule = await self.repo.get_work_schedule_by_id(
            work_schedule_id=work_schedule_id,
            organisation_id=organisation_id,
        )
        if not work_schedule:
            raise AppException(
                message="Work schedule not found",
                status_code=404,
                error_code="WORK_SCHEDULE_NOT_FOUND",
            )
        return await self.repo.update_organisation_work_schedule(work_schedule, data)
