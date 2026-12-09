from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class EmployeeSalaryStructureCreate(BaseModel):
    employee_id: UUID
    basic_salary: float
    hra: float
    conveyance: float
    effective_from: date
    effective_to: date | None = None


class EmployeeSalaryStructureUpdate(BaseModel):
    employee_id: UUID | None = None
    basic_salary: float | None = None
    hra: float | None = None
    conveyance: float | None = None
    effective_from: date | None = None
    effective_to: date | None = None


class EmployeeSalaryStructureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    basic_salary: float
    hra: float
    conveyance: float
    effective_from: date
    effective_to: date | None = None
