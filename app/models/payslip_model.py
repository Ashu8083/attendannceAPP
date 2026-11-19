import uuid
from decimal import Decimal

from sqlalchemy import (
    ForeignKey,
    UUID,
    Numeric,
    Double,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.db.timestamp import TimestampMixin


class PaySlip(Base, TimestampMixin):
    __tablename__ = "payslip"

    __table_args__ = (
        UniqueConstraint(
            "payroll_id",
            "employee_id",
            name="uq_payroll_employee"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    payroll_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payroll_roll.id"),
        nullable=False,
    )

    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id"),
        nullable=False,
    )

    total_working_days: Mapped[Decimal] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    paid_days: Mapped[Decimal] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    lop_days: Mapped[Decimal] = mapped_column(
       Integer,
        nullable=False,
        default=0,
    )

    gross_salary: Mapped[Decimal] = mapped_column(
        Double,
        nullable=False,
        default=0,
    )

    total_earnings: Mapped[Decimal] = mapped_column(
        Double,
        nullable=False,
        default=0,
    )

    total_deductions: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=0,
    )

    net_salary: Mapped[Decimal] = mapped_column(
       Double,
        nullable=False,
        default=0,
    )

    pdf_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    employee = relationship(
        "Employees",
        backref="payslips",
    )