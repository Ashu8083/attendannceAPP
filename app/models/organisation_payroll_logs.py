import uuid
from decimal import Decimal
from uuid import UUID
from sqlalchemy.orm import relationship,mapped_column,Mapped
from sqlalchemy import UUID, Integer, Date, Boolean, UniqueConstraint, Index, ForeignKey, String

from app.db.database import Base
from db.timestamp import TimestampMixin


class OrganisationPayrollLogs(Base,TimestampMixin):

    __tablename__ = "organisation_payroll_logs"

    __table_args__ = (
        Index(
            "organisation_payroll_idx","organisation_branch_id"),
            Index("unique_idx","unique_id"),
            Index("month_idx","month"),
            Index("year_idx","year"),
        UniqueConstraint(
            "organisation_brnach_id",
                    "unique_id",
                    "created_at"
        ),
    )

    id :Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organisation_branch_id :Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organisations.id")
    )
    unique_id :Mapped[str] = mapped_column(
        String(225),
        unique=True,
    )
    duration :Mapped[Decimal] = mapped_column(
        Decimal(0),
        default=Decimal(0),
    )
    month:Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    year : Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    retry_count :Mapped[int] = mapped_column(
        Integer,
        default=0
    )
    is_success :Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )



