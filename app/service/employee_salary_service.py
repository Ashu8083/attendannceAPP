from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions.exception import AppException
from app.models.employee_salary_stucture_model import EmployeeSalaryStructure
from app.repo.EmployeeSalaryRepo import EmployeeSalaryRepo
from app.schemas.employee_salary_structure_schema import (
    EmployeeSalaryStructureCreate,
    EmployeeSalaryStructureUpdate,
)


class EmployeeSalaryService:
    def __init__(self, db: AsyncSession, employee_salary_repo: EmployeeSalaryRepo):
        self.db = db
        self.employee_salary_repo = employee_salary_repo

    async def get_employee_salary(self, employee_id: UUID):
        return await self.employee_salary_repo.get_employee_salary_roll(employee_id)

    async def create_employee_salary(self, schema: EmployeeSalaryStructureCreate):
        employee_record = await self.employee_salary_repo.get_employee_salary_roll(
            schema.employee_id
        )
        if employee_record is not None:
            raise AppException(
                message="Employee salary structure already exists",
                status_code=409,
                error_code="SALARY_STRUCTURE_EXISTS",
            )

        new_structure = EmployeeSalaryStructure(
            employee_id=schema.employee_id,
            basic_salary=schema.basic_salary,
            hra=schema.hra,
            conveyance=schema.conveyance,
            effective_from=schema.effective_from,
            effective_to=schema.effective_to,
        )
        return await self.employee_salary_repo.create_employee_salary_structure(new_structure)

    async def update_employee_salary(self, schema: EmployeeSalaryStructureUpdate):
        if schema.employee_id is None:
            raise AppException(
                message="employee_id is required",
                status_code=400,
                error_code="EMPLOYEE_ID_REQUIRED",
            )
        employee_record = await self.employee_salary_repo.get_employee_salary_roll(
            schema.employee_id
        )
        if employee_record is None:
            raise AppException(
                message="Employee salary does not exist",
                status_code=404,
                error_code="SALARY_STRUCTURE_NOT_FOUND",
            )

        return await self.employee_salary_repo.update_payroll_roll(schema, employee_record)

    async def update_status(self, employee_salary_id: UUID):
        employee_record = await self.employee_salary_repo.get_by_id(employee_salary_id)
        if employee_record is None:
            raise AppException(
                message="Employee salary does not exist",
                status_code=404,
                error_code="SALARY_STRUCTURE_NOT_FOUND",
            )

        return await self.employee_salary_repo.toggle_status(employee_record)
