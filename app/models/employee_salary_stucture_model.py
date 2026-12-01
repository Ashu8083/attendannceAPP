import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Date, Boolean, Numeric
from sqlalchemy.orm import relationship, Mapped, mapped_column

from app.db.database import Base
from app.db.timestamp import TimestampMixin


class EmployeeSalaryStructure(Base, TimestampMixin):

    __tablename__ = "employee_salary_stucture"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
    )

    basic_salary: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=0,
        nullable=False,
    )

    hra: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=0,
        nullable=False,
    )

    conveyance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=0,
        nullable=False,
    )

    effective_from: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    effective_to: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    employee: Mapped["Employee"] = relationship(
        "Employee",
        back_populates="employee_salary_structure",
    )

    salary_component: Mapped[list["SalaryComponent"]] = relationship(
        "SalaryComponent",
        back_populates="employee_salary_structure",
    )