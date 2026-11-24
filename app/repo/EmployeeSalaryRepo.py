from sqlalchemy.orm import Session
from uuid import UUID
from app.models import EmployeeSalaryStructure
from app.schemas.employee_salary_structure_schema import EmployeeSalaryStructureUpdate
from models import Employee


class EmployeeSalaryRepo:
    def __init__(self,
                 db: Session):
        self.db = db



    def create_employee_salary_structure(self,
                            model: EmployeeSalaryStructure,
                            ):
        self.db.add(model)
        self.db.commit()
        self.db.refresh(model)

        return model


    def update_payroll_roll(self,
                            schema : EmployeeSalaryStructureUpdate,
                            model : EmployeeSalaryStructure
                            ):

        for feild,value in schema.model_dump(exclude_unset=True).items():
            setattr(model, feild, value)

        self.db.add(EmployeeSalaryStructure)
        self.db.commit()
        self.db.refresh(EmployeeSalaryStructure)

        return EmployeeSalaryStructure

    def get_employee_salary_roll(self,
                                 employee_id :UUID):
        employee_salary_structure = self.db.query(EmployeeSalaryStructure).filter(EmployeeSalaryStructure.id == employee_id).first()
        return employee_salary_structure



