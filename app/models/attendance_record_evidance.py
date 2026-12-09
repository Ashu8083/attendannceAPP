import uuid

from sqlalchemy import UUID, Enum, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped,relationship,mapped_column

from app.db.database import Base

from app.db.timestamp import TimestampMixin
from app.enums.attandance_status import TypeAttendance


class AttendanceEvidence(Base,TimestampMixin):
    __tablename__ = "attendance_record_evidence"
    __table_args__ = (
        Index("idx_attendance_evidence_record_id", "attendance_record_id"),
    )
    id : Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    attendance_record_id : Mapped[uuid.UUID]\
        = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("attendance_records.id"),
        nullable=False,
    )
    face_match_score: Mapped[float] = mapped_column(
        Float,
        nullable=True,
    )
    type : Mapped[TypeAttendance | None] = mapped_column(
        Enum(TypeAttendance),
        nullable=True,
    )
    face_profile_url : Mapped[str] = mapped_column(
        String,
    )
    attendance_record = relationship(
        "Attendance",
    back_populates="attendance_evidence",)
