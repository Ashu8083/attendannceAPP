from pydantic import BaseModel
from sqlalchemy.orm import Mapped

from datetime import date


class EmployeeSalaryStructureCreate(BaseModel):

    employee_id: int
    basic_salary: float
    hra :float
    conveyance : float
    effective_from :date
    effective_to :date

class EmployeeSalaryStructureUpdate(BaseModel):
    employee_id: int | None = None
    basic_salary: float|None = None
    hra :float|None = None
    conveyance : float |None = None
    effective_from :date | None = None
    effective_to :date | None = None


class EmployeeSalaryStructureResponse(BaseModel):
    employee_id: int
    basic_salary: float
    hra :float
    conveyance : float
    effective_from :date
    effective_to :date
