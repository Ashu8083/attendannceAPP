import uuid
from datetime import date
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Float, Double, Date, Boolean
from sqlalchemy.orm import relationship,Mapped,mapped_column

from app.db.database import Base
from app.db.timestamp import TimestampMixin


class EmployeeSalaryStructure(Base,TimestampMixin):
    __tablename__ = 'employee_salary_stucture'

    id :Mapped[uuid.UUID] = mapped_column(
        primary_key = True,
        column_name = 'employee_salary_stucture_id',
        default_value = uuid.uuid4(),
    )

    employee_id :Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id")
    )
    basic_salary :Mapped[float] = mapped_column(
        Double,
        column_name = 'basic_salary',
        default_value = 0,
    )

    hra: Mapped[float] = mapped_column(
        Double,
        column_name='hra',
        default_value=0,
    )

    conveyance : Mapped[float] = mapped_column(
        Double,
        column_name='conveyance',
        default_value=0,
        nullable=True,
    )

    effective_from :Mapped[date] = mapped_column(
        Date,
        column_name='effective_from',
        nullable=True,
    )
    effective_to :Mapped[date] = mapped_column(
        Date,
    )

    is_active :Mapped[bool] = mapped_column(
        Boolean,
        default_value = False,
        column_name='is_active',
    )

    employee = relationship("Employee"
                           ,back_populates="employee_salary_structure")

    salary_component = relationship("SalaryComponent"
                                    ,back_populates="employee_salary_structure"
                                    )