from sqlalchemy.orm import Session
from uuid import UUID
from app.models.payroll_model import PayRoll
from app.schemas.payroll_schema import PayrollUpdateSchema




class PayrollRepo:
    def __init__(self,
                 db: Session,):

        self.db = db

    def create_payroll_row(self,
                           record : PayRoll
                           ):

                self.db.add(record)
                self.db.commit()
                self.db.refresh(record)
                return record


    def get_payroll_row(self,
                        payroll_id:UUID):

                record = self.db.query(PayRoll).filter(
                    PayRoll.payroll_id == payroll_id
                )
                return record

    def get_payroll_by_branchID(self,
                                branch_id:UUID):

                record = self.db.query(PayRoll).filter(
                    PayRoll.organisation_branch_id == branch_id
                ).all()

                return record

    def update_payroll_row(self,
                            record : PayRoll,
                            update_schema :PayrollUpdateSchema
                            ):

                for feild,value  in update_schema.model_dump(exclude_unset=True).items():
                    setattr(record, feild, value)


                self.db.add(record)
                self.db.commit()
                self.db.refresh(record)

                return record














