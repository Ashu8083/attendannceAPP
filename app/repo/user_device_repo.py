from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.userdevice_details import UserDeviceDetails
from app.schemas.userdevice_schema import UserDeviceUpdate


class UserDeviceDetailRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user_device: UserDeviceDetails) -> UserDeviceDetails:
        try:
            self.db.add(user_device)
            await self.db.flush()
            await self.db.refresh(user_device)
            return user_device
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(
        self,
        user_device: UserDeviceDetails,
        update_data: UserDeviceUpdate | None = None,
    ) -> UserDeviceDetails:
        try:
            if update_data is not None:
                for field, value in update_data.model_dump(exclude_unset=True).items():
                    setattr(user_device, field, value)
            self.db.add(user_device)
            await self.db.commit()
            await self.db.refresh(user_device)
            return user_device
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def flush_update(
        self,
        user_device: UserDeviceDetails,
    ) -> UserDeviceDetails:
        try:
            self.db.add(user_device)
            await self.db.flush()
            await self.db.refresh(user_device)
            return user_device
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.flush_update: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete(self, device: UserDeviceDetails) -> None:
        try:
            await self.db.delete(device)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.delete: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_fcm_token(self, fcm_token: str) -> UserDeviceDetails | None:
        try:
            stmt = select(UserDeviceDetails).where(
                UserDeviceDetails.firebase_fcm_token == fcm_token
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.get_by_fcm_token: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_user_active_device(
        self,
        user_id: UUID,
        device_unique_id: UUID | str,
    ) -> UserDeviceDetails | None:
        try:
            stmt = select(UserDeviceDetails).where(
                UserDeviceDetails.user_id == user_id,
                UserDeviceDetails.device_unique_id == device_unique_id,
                UserDeviceDetails.is_login.is_(True),
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.get_user_active_device: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_user_and_device_id(
        self,
        user_id: UUID,
        device_unique_id: UUID | str,
    ) -> UserDeviceDetails | None:
        try:
            stmt = select(UserDeviceDetails).where(
                UserDeviceDetails.user_id == user_id,
                UserDeviceDetails.device_unique_id == device_unique_id,
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in UserDeviceDetailRepo.get_by_user_and_device_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def logout_device(self, device_id: UUID, logout_time: datetime) -> None:
        try:
            stmt = (
                update(UserDeviceDetails)
                .where(UserDeviceDetails.id == device_id)
                .values(
                    is_login=False,
                    logout_time=logout_time,
                )
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.logout_device: %s", exc)
            raise DatabaseInternalError() from exc

    async def logout_all_devices(self, user_id: UUID, logout_time: datetime) -> None:
        try:
            stmt = (
                update(UserDeviceDetails)
                .where(UserDeviceDetails.user_id == user_id)
                .values(
                    is_login=False,
                    logout_time=logout_time,
                )
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserDeviceDetailRepo.logout_all_devices: %s", exc)
            raise DatabaseInternalError() from exc
