from uuid import UUID

from app.enums.departement_status import DepartmentStatusEnum
from app.exceptions.exception import AppException
from app.models.department_model import DepartmentModel
from app.repo.department_repo import DepartmentRepo
from app.schemas.department_schema import DepartmentCreate, DepartmentUpdate


class DepartmentService:
    def __init__(self, department_repo: DepartmentRepo):
        self.department_repo = department_repo

    async def get_all_department(self, organisation_id: UUID):
        return await self.department_repo.get_all(organisation_id)

    async def get_department(self, department_name: str, organisation_id: UUID):
        department = await self.department_repo.get_by_name(department_name, organisation_id)
        if not department:
            raise AppException(
                message=f"Department '{department_name}' not found",
                status_code=404,
                error_code="DEPARTMENT_NOT_FOUND",
            )
        return department

    async def create_department(
        self,
        departmentSchema: DepartmentCreate,
        organisation_id: UUID,
        department_head: UUID | None = None,
    ):
        existing = await self.department_repo.get_by_name(
            departmentSchema.name,
            organisation_id=organisation_id,
        )
        if existing:
            raise AppException(
                message="Department already exists",
                status_code=409,
                error_code="DEPARTMENT_ALREADY_EXISTS",
            )

        resolved_head = (
            department_head
            if department_head is not None
            else departmentSchema.department_head
        )
        department = DepartmentModel(
            name=departmentSchema.name,
            organisation_id=organisation_id,
            branch_id=departmentSchema.branch_id,
            department_head=resolved_head,
            department_status=DepartmentStatusEnum.ACTIVATE,
        )
        return await self.department_repo.create(department)

    async def update_department(
        self,
        department_id: int,
        update_data: DepartmentUpdate,
        organisation_id: UUID | None = None,
    ):
        department = await self.department_repo.get_by_id(department_id)
        if not department or (
            organisation_id is not None and department.organisation_id != organisation_id
        ):
            raise AppException(
                message="Department does not exist",
                status_code=404,
                error_code="DEPARTMENT_NOT_FOUND",
            )
        return await self.department_repo.update(department, update_data)

    async def soft_delete_department(self, department_name: str, organisation_id: UUID):
        department = await self.department_repo.get_by_name(
            department_name,
            organisation_id=organisation_id,
        )
        if not department:
            raise AppException(
                message="Department does not exist",
                status_code=404,
                error_code="DEPARTMENT_NOT_FOUND",
            )
        return await self.department_repo.update_status(department, DepartmentStatusEnum.DELETED)
