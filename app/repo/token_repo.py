from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.token import Token


class TokenRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, token: Token) -> Token:
        try:
            self.db.add(token)
            await self.db.flush()
            await self.db.refresh(token)
            return token
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(self, token: Token) -> Token:
        try:
            self.db.add(token)
            await self.db.commit()
            await self.db.refresh(token)
            return token
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def flush_update(self, token: Token) -> Token:
        try:
            self.db.add(token)
            await self.db.flush()
            await self.db.refresh(token)
            return token
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.flush_update: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete(self, token: Token) -> None:
        try:
            await self.db.delete(token)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.delete: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_user_active_token(
        self,
        user_id: UUID,
        device_id: UUID,
    ) -> Token | None:
        try:
            stmt = select(Token).where(
                Token.user_id == user_id,
                Token.device_id == device_id,
                Token.is_revoked.is_(False),
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.get_user_active_token: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_user_tokens(self, user_id: UUID) -> List[Token]:
        try:
            stmt = select(Token).where(Token.user_id == user_id)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.get_user_tokens: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_token_by_device_id(self, device_id: UUID) -> Token | None:
        try:
            stmt = select(Token).where(Token.device_id == device_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.get_token_by_device_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_token(self, refresh_token: str) -> Token | None:
        try:
            stmt = select(Token).where(Token.refresh_token == refresh_token)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in TokenRepo.get_by_token: %s", exc)
            raise DatabaseInternalError() from exc
