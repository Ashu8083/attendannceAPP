import uuid
from decimal import Decimal

from app.db.database import  Base
from app.db.timestamp import  TimestampMixin
from app.enums.salary_component_enum import SalaryComponentEnum

from sqlalchemy.orm import relationship,Mapped,mapped_column
from sqlalchemy import Index, Integer, UUID, String, UniqueConstraint, ForeignKey, Enum, Boolean


class SalaryComponent(Base,TimestampMixin):

    __tablename__ = 'salary_component'
    __table_args__ = (
        Index('employee_salary_id_idx', 'id,employee_salary_strtucture_id'),
        UniqueConstraint('employee_id','employee_salary_strture_id'),
    )

    id : Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    employee_id : Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('employee.id'),
    )
    employee_structure_id : Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('employee_structure.id'),
    )
    component_name: str = mapped_column(
        String(225),
    )
    component_type: SalaryComponentEnum =  mapped_column(
        Enum(SalaryComponentEnum),
    )
    amount: Mapped[float] = mapped_column(
        Decimal(4,2),
    )
    is_taxable : Mapped[bool] = mapped_column(
        Boolean,
    )
    is_active: bool = mapped_column(
        Boolean,
        default=False,
    )
    employee = relationship("Employee",
                            back_populates="salary_component")
    employee_salary_structure = relationship(
        "EmployeeSalaryStructure",
        back_populates="salary_component",
    )



