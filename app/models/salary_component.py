import uuid
from enum import Enum as PyEnum
from sqlalchemy import (
    Index,
    String,
    UniqueConstraint,
    ForeignKey,
    Enum,
    Boolean,
    Numeric, Double,
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
from app.db.database import Base
from app.db.timestamp import TimestampMixin
from app.enums.salary_component_enum import SalaryComponentEnum
class SalaryComponent(Base, TimestampMixin):
    __tablename__ = "salary_component"
    __table_args__ = (
        Index("employee_salary_id_idx", "id", "employee_structure_id"),
        UniqueConstraint(
            "employee_id",
            "employee_structure_id",
            "component_name",
            name="uq_employee_salary_component",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
    )
    employee_structure_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employee_salary_stucture.id"),
        nullable=False,
    )
    component_name: Mapped[str] = mapped_column(
        String(225),
        nullable=False,
    )
    component_type: Mapped[SalaryComponentEnum] = mapped_column(
        Enum(SalaryComponentEnum),
        nullable=False,
    )
    amount: Mapped[float] = mapped_column(
        Double,
        nullable=False,
    )
    is_taxable: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    employee = relationship(
        "Employee",
        back_populates="salary_component",
    )
    employee_salary_structure= relationship(
        "EmployeeSalaryStructure",
        back_populates="salary_component",
    )