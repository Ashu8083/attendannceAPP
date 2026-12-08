from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.organisations import Organisation
from app.schemas.organisation_schema import OrganisationDetailsUpdate, OrganisationUpdateStatus


class OrganisationRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, organisation: Organisation) -> Organisation:
        try:
            self.db.add(organisation)
            await self.db.commit()
            await self.db.refresh(organisation)
            return organisation
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in OrganisationRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(
        self,
        organisation: Organisation,
        update_data: OrganisationDetailsUpdate | OrganisationUpdateStatus,
    ) -> Organisation:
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
            logger.exception("Internal repository error in OrganisationRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def delete(self, organisation: Organisation) -> None:
        try:
            await self.db.delete(organisation)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in OrganisationRepo.delete: %s", exc)
            raise DatabaseInternalError() from exc

    async def check_organisation(self, organisation_id: UUID) -> UUID | None:
        try:
            stmt = select(Organisation.id).where(Organisation.id == organisation_id)
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationRepo.check_organisation: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_organisation_id(self, organisation_code: str) -> UUID | None:
        try:
            stmt = select(Organisation.id).where(
                Organisation.organisation_code == organisation_code
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in OrganisationRepo.get_organisation_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def get_by_code(self, code: str) -> Organisation | None:
        try:
            stmt = select(Organisation).where(Organisation.organisation_code == code)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in OrganisationRepo.get_by_code: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_id(self, organisation_id: UUID) -> Organisation | None:
        try:
            stmt = select(Organisation).where(Organisation.id == organisation_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in OrganisationRepo.get_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_email(self, organisation_email: str) -> Organisation | None:
        try:
            stmt = select(Organisation).where(
                Organisation.organisation_email == organisation_email
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in OrganisationRepo.get_by_email: %s", exc)
            raise DatabaseInternalError() from exc
