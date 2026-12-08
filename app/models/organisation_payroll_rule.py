import uuid

from datetime import time, datetime

from app.db.database import Base
from app.db.timestamp import TimestampMixin
from app.enums.pay_roll_eums import PayRollPeriod

from sqlalchemy import (
    UUID as SqlUUID,
    ForeignKey,
    Integer,
    Enum,
    Boolean,
    Time,
    DateTime,
    String,
    UniqueConstraint,
    Index,
)

from sqlalchemy.orm import mapped_column, Mapped, relationship


class OrganisationPayrollRule(Base, TimestampMixin):

    __tablename__ = "organisation_payroll_rule"

    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            name="uq_organisation_payroll_rule"
        ),
        Index(
            "idx_payroll_rule_next_run",
            "next_run_at",
            postgresql_where="auto_generate = true"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        SqlUUID,
        primary_key=True,
        default=uuid.uuid4,
    )

    organisation_id: Mapped[uuid.UUID] = mapped_column(
        SqlUUID,
        ForeignKey("organisation.id"),
        nullable=False,
    )

    organisation_branch_id: Mapped[uuid.UUID | None] = mapped_column(
        SqlUUID,
        ForeignKey("branches.id"),
        nullable=True,
    )

    # Payroll configuration
    payroll_day: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    payroll_period: Mapped[PayRollPeriod] = mapped_column(
        Enum(PayRollPeriod),
        default=PayRollPeriod.UNKNOWN,
        nullable=False,
    )

    processing_time: Mapped[time] = mapped_column(
        Time,
        default=time(1, 0),
        nullable=False,
    )

    timezone: Mapped[str] = mapped_column(
        String(50),
        default="Asia/Kolkata",
        nullable=False,
    )

    # Scheduler configuration
    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    auto_generate: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    need_hr_approval: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    auto_generate_payslip: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        SqlUUID,
        ForeignKey("employees.id"),
        nullable=True,
    )

    branch = relationship(
        "Branch",
        back_populates="payroll_rules",
    )