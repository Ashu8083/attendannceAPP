from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy.sql.ddl import CreateSchema

from app.schemas.payslip_schema import (PaySlipCreateSchema,
                                        PaySlipUpdateSchema,
                                        PayslipResponse)

from models import PaySlip


class PayslipRepo:

    def __init__(self,
                 db:Session,):

        self.db = db


    def create_payslip(self,
                       model : PaySlip):

        self.db.add(model)
        self.db.commit()
        self.db.refresh(model)
        return model

    def update_payslip(self,
                       schema : PaySlipUpdateSchema ,
                       model : PaySlip):

        for feild,value in schema.model_dump.items():
            setattr(model, feild, value)

        self.db.add(model)
        self.db.commit()
        self.db.refresh(model)

        return model


    def get_payslip_by_id(self,
                       payslip_id: UUID):

        payslip_record = self.db.query(PaySlip).filter(PaySlip.id == payslip_id).first()
        return payslip_record

    def get_payslip_by_employee_id(self,
                                   employee_id: UUID):

        payslip_record = self.db.query(PaySlip).filter(
            PaySlip.employee_id == employee_id
        )
        return payslip_record


