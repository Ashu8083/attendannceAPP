from datetime import date

from pydantic import BaseModel
from uuid import UUID

from app.enums.pay_roll_eums import PayrollStatus


class PayrollCreateSchema(BaseModel):

        organisation_branch_id: UUID
        payroll_month: int
        payroll_year: int
        status : PayrollStatus
        total_employees : int
        total_gross_salary: float
        total_net_salary: float
        approval_date : date | None = None
        approved_by : UUID | None = None


class PayrollUpdateSchema(BaseModel):

    organisation_branch_id: UUID | None = None
    payroll_month: int | None = None
    payroll_year: int | None = None
    status: PayrollStatus | None = None
    total_employees: int | None = None
    total_gross_salary: float| None = None
    total_net_salary: float| None = None
    approval_date: date | None = None
    approved_by: UUID | None = None

class PayRollResponseSchema(BaseModel):

    id : UUID
    organisation_branch_id: UUID | None = None
    payroll_month: int | None = None
    payroll_year: int | None = None
    status: PayrollStatus | None = None
    total_employees: int | None = None
    total_gross_salary: float | None = None
    total_net_salary: float | None = None
    approval_date: date | None = None
    approved_by: UUID | None = None




