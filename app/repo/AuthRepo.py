from datetime import date, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.temp_otp_storage import TempOtpStorage


class AuthRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_otp(self, otp_record: TempOtpStorage) -> TempOtpStorage:
        try:
            self.db.add(otp_record)
            await self.db.commit()
            await self.db.refresh(otp_record)
            return otp_record
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AuthRepo.create_otp: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_otp(self, otp_record: TempOtpStorage) -> TempOtpStorage:
        try:
            self.db.add(otp_record)
            await self.db.flush()
            await self.db.refresh(otp_record)
            return otp_record
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AuthRepo.update_otp: %s", exc)
            raise DatabaseInternalError() from exc

    async def commit_otp(self, otp_record: TempOtpStorage) -> TempOtpStorage:
        try:
            self.db.add(otp_record)
            await self.db.commit()
            await self.db.refresh(otp_record)
            return otp_record
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AuthRepo.commit_otp: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_active_otp(self, user_id: UUID) -> TempOtpStorage | None:
        try:
            current_time = datetime.now().time()
            stmt = select(TempOtpStorage).where(
                TempOtpStorage.user_id == user_id,
                TempOtpStorage.date == date.today(),
                TempOtpStorage.is_expired.is_(False),
                TempOtpStorage.expire_time > current_time,
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AuthRepo.get_active_otp: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_otp_by_user_id(self, user_id: UUID) -> TempOtpStorage | None:
        try:
            stmt = select(TempOtpStorage).where(TempOtpStorage.user_id == user_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AuthRepo.get_otp_by_user_id: %s", exc)
            raise DatabaseInternalError() from exc
