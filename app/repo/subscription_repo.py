from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.enums.subcription_type import SubscriptionStatusORG
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.subcription_model import Subscription


class SubscriptionRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_subscription(self, subscription: Subscription) -> Subscription:
        try:
            self.db.add(subscription)
            await self.db.commit()
            await self.db.refresh(subscription)
            return subscription
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SubscriptionRepo.create_subscription: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_organisation_subscription(self, subscription: Subscription) -> Subscription:
        try:
            self.db.add(subscription)
            await self.db.commit()
            await self.db.refresh(subscription)
            return subscription
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SubscriptionRepo.update_organisation_subscription: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def suspend_organisation_subscription(self, subscription: Subscription) -> Subscription:
        try:
            subscription.subscription_status = SubscriptionStatusORG.SUSPENDED
            return await self.update_organisation_subscription(subscription)
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SubscriptionRepo.suspend_organisation_subscription: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def expire_organisation_subscription(self, subscription: Subscription) -> Subscription:
        try:
            subscription.subscription_status = SubscriptionStatusORG.EXPIRED
            return await self.update_organisation_subscription(subscription)
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in SubscriptionRepo.expire_organisation_subscription: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_subscribe(self, organisation_id: UUID) -> Subscription | None:
        try:
            stmt = select(Subscription).where(Subscription.organisation_id == organisation_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SubscriptionRepo.get_subscribe: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_all_subscriptions(self) -> List[Subscription]:
        try:
            stmt = select(Subscription)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in SubscriptionRepo.get_all_subscriptions: %s", exc)
            raise DatabaseInternalError() from exc
