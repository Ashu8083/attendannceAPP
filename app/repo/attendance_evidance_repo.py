from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.attendance_record_evidance import AttendanceEvidence


class AttendanceEvidenceRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, evidence: AttendanceEvidence) -> AttendanceEvidence:
        try:
            self.db.add(evidence)
            await self.db.flush()
            await self.db.refresh(evidence)
            return evidence
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceEvidenceRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_id(self, evidence_id: UUID) -> AttendanceEvidence | None:
        try:
            stmt = select(AttendanceEvidence).where(AttendanceEvidence.id == evidence_id)
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in AttendanceEvidenceRepo.get_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_attendance_id(
        self,
        attendance_record_id: UUID,
    ) -> List[AttendanceEvidence]:
        try:
            stmt = select(AttendanceEvidence).where(
                AttendanceEvidence.attendance_record_id == attendance_record_id
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in AttendanceEvidenceRepo.get_by_attendance_id: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
