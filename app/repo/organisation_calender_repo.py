from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models import Holidays, OrganisationCalendar, OrganisationWorkSchedule
from app.schemas.organisation_calendar import (
    HolidayUpdate,
    OrganisationCalendarUpdate,
    OrganisationWorkScheduleUpdate,
)


class OrganisationCalendarRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_organisation_calendar(
        self,
        organisation: OrganisationCalendar,
    ) -> OrganisationCalendar:
        try:
            self.db.add(organisation)
            await self.db.commit()
            await self.db.refresh(organisation)
            return organisation
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.create_organisation_calendar: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_organisation_holiday_calendar(
        self,
        holiday: Holidays,
    ) -> Holidays:
        try:
            self.db.add(holiday)
            await self.db.commit()
            await self.db.refresh(holiday)
            return holiday
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.create_organisation_holiday_calendar: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_organisation_work_schedule(
        self,
        work_schedule: OrganisationWorkSchedule,
    ) -> OrganisationWorkSchedule:
        try:
            self.db.add(work_schedule)
            await self.db.commit()
            await self.db.refresh(work_schedule)
            return work_schedule
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.create_organisation_work_schedule: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_calendar_by_id(
        self,
        calendar_id: UUID,
        organisation_id: UUID | None = None,
    ) -> OrganisationCalendar | None:
        try:
            stmt = select(OrganisationCalendar).where(
                OrganisationCalendar.id == calendar_id
            )
            if organisation_id is not None:
                stmt = stmt.where(
                    OrganisationCalendar.organisation_id == organisation_id
                )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.get_calendar_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_organisation_calendar_by_id(
        self,
        organisation_id: UUID,
    ) -> OrganisationCalendar | None:
        try:
            stmt = select(OrganisationCalendar).where(
                OrganisationCalendar.organisation_id == organisation_id
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.get_organisation_calendar_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_organisation_holiday_calendar_by_id(
        self,
        organisation_id: UUID,
    ) -> list[Holidays]:
        try:
            stmt = (
                select(Holidays)
                .join(
                    OrganisationCalendar,
                    Holidays.organisation_calender_id == OrganisationCalendar.id,
                )
                .where(OrganisationCalendar.organisation_id == organisation_id)
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.get_organisation_holiday_calendar_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_organisation_work_schedule_by_id(
        self,
        organisation_id: UUID,
    ) -> list[OrganisationWorkSchedule]:
        try:
            stmt = (
                select(OrganisationWorkSchedule)
                .join(
                    OrganisationCalendar,
                    OrganisationWorkSchedule.calendar_id == OrganisationCalendar.id,
                )
                .where(OrganisationCalendar.organisation_id == organisation_id)
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.get_organisation_work_schedule_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_holidays_by_month_and_year(
        self,
        year: int,
        month: int | None,
        page: int,
        limit: int,
        organisation_id: UUID,
    ):
        try:
            base_stmt = (
                select(Holidays)
                .join(
                    OrganisationCalendar,
                    Holidays.organisation_calender_id == OrganisationCalendar.id,
                )
                .where(OrganisationCalendar.organisation_id == organisation_id)
            )

            if month:
                start_date = date(year, month, 1)
                end_date = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
            else:
                start_date = date(year, 1, 1)
                end_date = date(year + 1, 1, 1)

            base_stmt = base_stmt.where(
                Holidays.holidays_date >= start_date,
                Holidays.holidays_date < end_date,
            )

            count_stmt = select(func.count()).select_from(base_stmt.subquery())
            total_res = await self.db.execute(count_stmt)
            total = total_res.scalar_one() or 0

            offset = (page - 1) * limit
            paged_stmt = (
                base_stmt.order_by(Holidays.holidays_date.asc())
                .offset(offset)
                .limit(limit)
            )
            holidays_res = await self.db.execute(paged_stmt)
            return list(holidays_res.scalars().all()), total
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.get_holidays_by_month_and_year: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_holiday_by_id(
        self,
        holiday_id: UUID,
        organisation_id: UUID | None = None,
    ) -> Holidays | None:
        try:
            stmt = select(Holidays).where(Holidays.id == holiday_id)
            if organisation_id is not None:
                stmt = stmt.join(
                    OrganisationCalendar,
                    Holidays.organisation_calender_id == OrganisationCalendar.id,
                ).where(OrganisationCalendar.organisation_id == organisation_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.get_holiday_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_work_schedule_by_id(
        self,
        work_schedule_id: UUID,
        organisation_id: UUID | None = None,
    ) -> OrganisationWorkSchedule | None:
        try:
            stmt = select(OrganisationWorkSchedule).where(
                OrganisationWorkSchedule.id == work_schedule_id
            )
            if organisation_id is not None:
                stmt = stmt.join(
                    OrganisationCalendar,
                    OrganisationWorkSchedule.calendar_id == OrganisationCalendar.id,
                ).where(OrganisationCalendar.organisation_id == organisation_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.get_work_schedule_by_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def update_organisation_calendar(
        self,
        organisation: OrganisationCalendar,
        update_data: OrganisationCalendarUpdate,
    ) -> OrganisationCalendar:
        try:
            for field, value in update_data.model_dump(exclude_unset=True).items():
                setattr(organisation, field, value)
            self.db.add(organisation)
            await self.db.commit()
            await self.db.refresh(organisation)
            return organisation
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.update_organisation_calendar: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def update_organisation_holiday_calendar(
        self,
        holiday: Holidays,
        update_data: HolidayUpdate,
    ) -> Holidays:
        try:
            for field, value in update_data.model_dump(exclude_unset=True).items():
                setattr(holiday, field, value)
            self.db.add(holiday)
            await self.db.commit()
            await self.db.refresh(holiday)
            return holiday
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.update_organisation_holiday_calendar: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def update_organisation_work_schedule(
        self,
        work_schedule: OrganisationWorkSchedule,
        update_data: OrganisationWorkScheduleUpdate,
    ) -> OrganisationWorkSchedule:
        try:
            for field, value in update_data.model_dump(exclude_unset=True).items():
                setattr(work_schedule, field, value)
            self.db.add(work_schedule)
            await self.db.commit()
            await self.db.refresh(work_schedule)
            return work_schedule
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationCalendarRepo.update_organisation_work_schedule: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
