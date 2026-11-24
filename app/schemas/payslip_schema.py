from uuid import UUID

from pydantic import  BaseModel
from sqlalchemy.orm import Mapped


class PaySlipCreateSchema(BaseModel):

    payroll_id: UUID
    employee_id: UUID
    total_working_days: int
    paid_days: int
    lop_days: int
    gross_salary: int
    total_earnings: float
    total_deductions : float
    net_salary: float


class PaySlipUpdateSchema(BaseModel):


    payroll_id: UUID | None= None
    employee_id: UUID | None = None

    total_working_days: int | None = None
    paid_days: int | None = None
    lop_days: int | None = None

    gross_salary: int | None = None
    total_earnings: float | None = None

    total_deductions: float| None = None
    net_salary: float | None = None


class PayslipResponse(BaseModel):

    id: UUID
    payroll_id: UUID | None = None
    employee_id: UUID | None = None

    total_working_days: int | None = None
    paid_days: int | None = None
    lop_days: int | None = None

    gross_salary: int | None = None
    total_earnings: float | None = None

    total_deductions: float | None = None
    net_salary: float | None = None

    pdf_url: str | None = None

