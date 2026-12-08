import uuid
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.db.timestamp import TimestampMixin


class OrganisationPayrollLogs(Base, TimestampMixin):
    __tablename__ = "organisation_payroll_logs"

    __table_args__ = (
        Index("organisation_payroll_idx", "organisation_branch_id"),
        Index("unique_idx", "unique_id"),
        Index("month_idx", "month"),
        Index("year_idx", "year"),
        UniqueConstraint(
            "organisation_branch_id",
            "unique_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organisation_branch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("branches.id"),
    )
    unique_id: Mapped[str] = mapped_column(
        String(225),
        unique=True,
    )
    duration: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal(0),
    )
    month: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    year: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    retry_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    is_success: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
    )

    branch = relationship(
        "Branch",
        back_populates="payroll_logs",
    )
