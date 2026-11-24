from bdb import effective

from uuid import UUID
from sqlalchemy.orm import Session
from app.repo.EmployeeSalaryRepo import EmployeeSalaryRepo
from models import EmployeeSalaryStructure
from schemas.employee_salary_structure_schema import EmployeeSalaryStructureUpdate


class EmployeeSalaryService:
    def __inti__(self,
                 db: Session,
                 employee_salary_repo: EmployeeSalaryRepo):
        self.db = db
        self.employee_salary_repo : EmployeeSalaryRepo = employee_salary_repo


    def get_employee_salary(self,
                            employee_id :int):
        employee_salary = self.employee_salary_repo.get_employee_salary_roll(employee_id)

        return employee_salary

    def create_employee_salary(self,
                                schema:EmployeeSalaryStructure):

        employee_record = self.employee_salary_repo.get_employee_salary_roll(
            schema.employee_id
        )
        if employee_record is None:
            EmployeeSalaryStructure(
                employee_id=schema.employee_id,
                basic_salary=schema.basic_salary,
                hra=schema.hra,
                conveyance=schema.conveyance,
                effective_from=schema.effective_from,
                effective_to=schema.effective_to
            )
            self.employee_salary_repo.create_employee_salary_structure(
                employee_record
            )

            return employee_record
        else:
            raise Exception('Employee salary already exists')


    def update_employee_salary(self,
                               schema:EmployeeSalaryStructureUpdate,):
        employee_record = self.employee_salary_repo.get_employee_salary_roll(
            schema.employee_id
        )
        if employee_record is None:
            raise Exception('Employee salary does not exist')

        
    def update_status(self,
                      employee_salary_id: UUID):

        employee_record = self.employee_salary_repo.get_employee_salary_roll(
                                                               employee_salary_id
                                                                 )

        if employee_record is None:
            raise Exception('Employee salary does not exist')

        employee_record.is_active = employee_record.is_active

        return employee_record

