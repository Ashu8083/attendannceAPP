import uuid

from sqlalchemy.orm import Session
from app.models.payroll_model import PayRoll
from app.repo.payroll_repo import PayrollRepo
from app.schemas.payroll_schema import (
            PayRollResponseSchema,
            PayrollCreateSchema,
            PayrollUpdateSchema,
            )




class PayRollService:
    def __init__(self,
                 db: Session,
                 repo:PayrollRepo):
        self.db = db
        self.repo : PayrollRepo= repo

    def create_payroll_service(self,
                               schema :PayrollCreateSchema):

        payroll = PayRoll(
                    organisation_branach_id = schema.organisation_branch_id,
                    payroll_month = schema.payroll_month,
                    payroll_year = schema.payroll_year,
                    status = schema.status,
                    total_employee = schema.total_employees,
                    total_gross_schema = schema.total_gross_salary,
                    total_net_salary = schema.total_net_salary,
                    approval_date = schema.approval_date,
                    approved_by = schema.approved_by,
                )


        payroll_record  =self.repo.create(payroll)
        return payroll_record


    def update_payroll_service(self,
                               schema : PayrollUpdateSchema,
                               payroll_id :uuid.UUID):
        payroll_record = self.repo.get_payroll_row(
            payroll_id = payroll_id,
        )
        if not payroll_record:
            raise Exception("Payroll not found")


        payroll_record =self.repo.update_payroll_row(
            record = payroll_record,
            update_schema = schema
        )

        return payroll_record

    def get_payroll_record_by_organisation_branch(self,
                                                  organisation_branch_id :uuid.UUID,):
        payroll_record = self.repo.get_payroll_by_branchID(
            branch_id = organisation_branch_id,
        )
        if not payroll_record:
            raise Exception("Payroll not found")
        return payroll_record


    def get_payroll_record_by_id(self ,
                                 payroll_id :uuid.UUID):
        payroll_record = self.repo.get_payroll_row(payroll_id)
        if not payroll_record:
            raise Exception("Payroll not found")
        return payroll_record
