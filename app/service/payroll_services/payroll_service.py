import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payroll_model import PayRoll
from app.repo.payroll_repo import PayrollRepo
from app.schemas.payroll_schema import PayrollCreateSchema, PayrollUpdateSchema


class PayRollService:
    def __init__(self, db: AsyncSession, repo: PayrollRepo):
        self.db = db
        self.repo = repo

    async def create_payroll_service(self, schema: PayrollCreateSchema):
        payroll = PayRoll(
            organisation_branch_id=schema.organisation_branch_id,
            payroll_month=schema.payroll_month,
            payroll_year=schema.payroll_year,
            status=schema.status,
            total_employees=schema.total_employees,
            total_gross_salary=schema.total_gross_salary,
            total_net_salary=schema.total_net_salary,
            approval_date=schema.approval_date,
            approved_by=schema.approved_by,
        )
        return await self.repo.create_payroll_row(payroll)

    async def update_payroll_service(self, schema: PayrollUpdateSchema, payroll_id: uuid.UUID):
        payroll_record = await self.repo.get_payroll_row(payroll_id=payroll_id)
        if not payroll_record:
            raise Exception("Payroll not found")
        return await self.repo.update_payroll_row(
            record=payroll_record,
            update_schema=schema,
        )

    async def get_payroll_record_by_organisation_branch(
        self,
        organisation_branch_id: uuid.UUID,
    ):
        payroll_record = await self.repo.get_payroll_by_branchID(
            branch_id=organisation_branch_id,
        )
        if not payroll_record:
            raise Exception("Payroll not found")
        return payroll_record

    async def get_payroll_record_by_id(self, payroll_id: uuid.UUID):
        payroll_record = await self.repo.get_payroll_row(payroll_id)
        if not payroll_record:
            raise Exception("Payroll not found")
        return payroll_record
