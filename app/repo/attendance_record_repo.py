from datetime import date
from typing import List, Set, Tuple
from uuid import UUID

from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.logging_config import logger
from app.enums.attandance_status import AttendanceStatus
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.attendance_record_model import Attendance
from app.schemas.attendance_schema import AttendanceUpdate


class AttendanceRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, attendance: Attendance) -> Attendance:
        try:
            self.db.add(attendance)
            await self.db.flush()
            await self.db.refresh(attendance)
            return attendance
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def commit_create(self, attendance: Attendance) -> Attendance:
        try:
            self.db.add(attendance)
            await self.db.commit()
            await self.db.refresh(attendance)
            return attendance
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.commit_create: %s", exc)
            raise DatabaseInternalError() from exc

    async def flush_update(self, attendance: Attendance) -> Attendance:
        try:
            self.db.add(attendance)
            await self.db.flush()
            await self.db.refresh(attendance)
            return attendance
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.flush_update: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(
        self,
        attendance: Attendance,
        update_data: AttendanceUpdate | None = None,
    ) -> Attendance:
        try:
            if update_data is not None:
                for field, value in update_data.model_dump(exclude_unset=True).items():
                    if field not in ("date", "employee_code"):
                        setattr(attendance, field, value)
            self.db.add(attendance)
            await self.db.commit()
            await self.db.refresh(attendance)
            return attendance
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete(self, attendance: Attendance) -> None:
        try:
            await self.db.delete(attendance)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.delete: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_attendance_by_date(
        self,
        attendance_date: date,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> Attendance | None:
        try:
            stmt = (
                select(Attendance)
                .options(selectinload(Attendance.attendance_evidence))
                .where(
                    Attendance.employee_id == employee_id,
                    Attendance.organisation_id == organisation_id,
                    Attendance.attendance_date == attendance_date,
                )
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_employee_attendance_by_date: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_today_punch_in(
        self,
        organisation_id: UUID,
        employee_id: UUID,
    ) -> Attendance | None:
        try:
            stmt = select(Attendance).where(
                Attendance.attendance_date == date.today(),
                Attendance.employee_id == employee_id,
                Attendance.organisation_id == organisation_id,
                Attendance.is_punchin.is_(True),
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_today_punch_in: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_today_punch_out(
        self,
        organisation_id: UUID,
        employee_id: UUID,
    ) -> Attendance | None:
        try:
            stmt = select(Attendance).where(
                Attendance.attendance_date == date.today(),
                Attendance.employee_id == employee_id,
                Attendance.organisation_id == organisation_id,
                Attendance.is_punchout.is_(True),
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_today_punch_out: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_today_attendance(
        self,
        organisation_id: UUID,
        employee_id: UUID,
    ) -> Attendance | None:
        try:
            stmt = (
                select(Attendance)
                .options(joinedload(Attendance.attendance_evidence))
                .where(
                    Attendance.organisation_id == organisation_id,
                    Attendance.attendance_date == date.today(),
                    Attendance.employee_id == employee_id,
                )
            )
            result = await self.db.execute(stmt)
            return result.unique().scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_employee_today_attendance: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_today_attendance(self, organisation_id: UUID) -> List[Attendance]:
        try:
            stmt = select(Attendance).where(
                Attendance.organisation_id == organisation_id,
                Attendance.attendance_date == date.today(),
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_today_attendance: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_attendance(
        self,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> List[Attendance]:
        try:
            stmt = select(Attendance).where(
                Attendance.employee_id == employee_id,
                Attendance.organisation_id == organisation_id,
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_employee_attendance: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_attendance_by_date(
        self,
        attendance_date: date,
        organisation_id: UUID,
    ) -> List[Attendance]:
        try:
            stmt = select(Attendance).where(
                Attendance.organisation_id == organisation_id,
                Attendance.attendance_date == attendance_date,
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_attendance_by_date: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_attendance_by_month(
        self,
        month: int,
        organisation_id: UUID,
        year: int | None = None,
    ) -> List[Attendance]:
        try:
            stmt = select(Attendance).where(
                Attendance.organisation_id == organisation_id,
                extract("month", Attendance.attendance_date) == month,
            )
            if year is not None:
                stmt = stmt.where(extract("year", Attendance.attendance_date) == year)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_attendance_by_month: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_present_employee(
        self,
        organisation_id: UUID,
        attendance_date: date,
    ) -> Set[UUID]:
        try:
            stmt = select(Attendance.employee_id).where(
                Attendance.organisation_id == organisation_id,
                Attendance.attendance_date == attendance_date,
                Attendance.status == AttendanceStatus.PRESENT,
            )
            result = await self.db.execute(stmt)
            return {row for row in result.scalars().all()}
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_present_employee: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_employee_month_attendance(
        self,
        month: int,
        year: int,
        organisation_id: UUID,
        employee_id: UUID,
        page: int | None = None,
        page_size: int | None = None,
    ) -> Tuple[List[Attendance], int]:
        try:
            start_date = date(year, month, 1)
            end_date = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)

            stmt = (
                select(Attendance)
                .where(
                    Attendance.organisation_id == organisation_id,
                    Attendance.employee_id == employee_id,
                    Attendance.attendance_date >= start_date,
                    Attendance.attendance_date < end_date,
                )
                .options(
                    selectinload(Attendance.employee),
                    selectinload(Attendance.attendance_evidence),
                )
                .order_by(Attendance.attendance_date)
            )

            if page_size is not None and page_size > 0:
                eff_page = page or 1
                offset = (eff_page - 1) * page_size
                stmt = stmt.offset(offset).limit(page_size)

            records_res = await self.db.execute(stmt)
            records = list(records_res.scalars().all())

            count_stmt = (
                select(func.count())
                .select_from(Attendance)
                .where(
                    Attendance.organisation_id == organisation_id,
                    Attendance.employee_id == employee_id,
                    Attendance.attendance_date >= start_date,
                    Attendance.attendance_date < end_date,
                )
            )
            total_res = await self.db.execute(count_stmt)
            total = total_res.scalar_one() or 0
            return records, total
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceRepo.get_employee_month_attendance: %s", exc)
            raise DatabaseInternalError() from exc
