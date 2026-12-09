import asyncio
from datetime import datetime
from pathlib import Path
from uuid import UUID

from pydantic import EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.db.UnitOfWork import UnitOfWork
from app.email_service.service import email_service
from app.enums.employee_status import EmployeeStatus
from app.enums.scops import AccountType
from app.enums.user_status_enums import UserStatus
from app.exceptions.custom_exception import (
    EmailAlreadyExists,
    EmployeeAlreadyExists,
    EmployeeNotFound,
    OraganisationNotFound,
    RoleNotFound,
    UserNotFound,
)
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models import Employee, EmployeeDetails, EmployeeRoles, User
from app.repo.RolePermissionRepo.organisation_role_permission import (
    OrganisationLevelRolePermissionsRepo,
)
from app.repo.department_repo import DepartmentRepo
from app.repo.employee_repo import EmployeeRepo
from app.repo.organisation_repo import OrganisationRepo
from app.repo.user_repo import UserRepo
from app.schemas.employee_schema import (
    CreateAdminEmployee,
    CreateEmployee,
    CreateEmployeeDetails,
    EmployeeDetailsUpdate,
    EmployeeStatusUpdate,
)
from app.utils.loacl_storage_implementation import LocalFileService

UPLOAD_DIR = Path("uploads")


class EmployeeService:
    def __init__(
        self,
        employee_repo: EmployeeRepo,
        user_repo: UserRepo,
        organisation_repo: OrganisationRepo,
        organisation_role_repo: OrganisationLevelRolePermissionsRepo,
        fileService: LocalFileService,
        db: AsyncSession,
        department_repo: DepartmentRepo,
    ):
        self.employeeRepo = employee_repo
        self.userRepo = user_repo
        self.fileService = fileService
        self.organisation_repo = organisation_repo
        self.organisation_role_repo = organisation_role_repo
        self.department_repo = department_repo
        self.db = db

    async def generate_employee_code_by_organisation_id(self, oranisation_id: UUID) -> str:
        organisation_id = await self.organisation_repo.check_organisation(oranisation_id)
        if not organisation_id:
            raise OraganisationNotFound(None)
        return await self.employeeRepo.generate_employee_code(organisation_id)

    async def generate_employee_code(self, organisation_code: str) -> str:
        organisation_id = await self.organisation_repo.get_organisation_id(organisation_code)
        if not organisation_id:
            raise OraganisationNotFound(organisation_code)
        return await self.employeeRepo.generate_employee_code(organisation_id)

    async def get_employee_profile_picture(self, employee_id: UUID):
        return await self.employeeRepo.get_employee_profile_image(employee_id)

    async def add_existing_user_to_organisation(
        self,
        organisation_code: str,
        user_email: EmailStr,
        employee_detail_schema: CreateEmployeeDetails,
    ):
        organisation_id = await self.organisation_repo.get_organisation_id(organisation_code)
        if not organisation_id:
            raise OraganisationNotFound(organisation_code)

        user = await self.userRepo.get_by_email(user_email=str(user_email))
        if not user:
            raise UserNotFound(str(user_email))
        if user.employee:
            raise EmployeeAlreadyExists()

        employee_code = await self.employeeRepo.generate_employee_code(organisation_id=organisation_id)

        async with UnitOfWork(self.db):
            if user.account_type != AccountType.SYSTEM:
                user.account_type = AccountType.ORGANISATION
                user.organisation_id = organisation_id
                self.db.add(user)
            elif user.organisation_id is None:
                user.organisation_id = organisation_id
                self.db.add(user)

            employee_model = Employee(
                user_id=user.id,
                organisation_id=organisation_id,
                employee_code=employee_code,
                employee_status=EmployeeStatus.ACTIVE,
            )
            employee = await self.employeeRepo.create_employee(employee_model)

            details_model = EmployeeDetails(
                employee_id=employee.id,
                full_name=user.full_name,
                dob=employee_detail_schema.dob,
                gender=employee_detail_schema.gender,
                marital_status=employee_detail_schema.marital_status,
                address=employee_detail_schema.address,
                city=employee_detail_schema.city,
                state=employee_detail_schema.state,
            )
            employee_details = await self.employeeRepo.create_employee_details(details_model)

        return {
            "employee": employee,
            "employee_details": employee_details,
        }

    async def create_employee_service(self, organisation_id: UUID, employee_schema: CreateEmployee):
        existing_user = await self.userRepo.get_by_email(user_email=str(employee_schema.email))
        if existing_user:
            raise EmailAlreadyExists()

        department_id = None
        if employee_schema.department:
            department_id = await self.department_repo.get_id_by_name(
                organisation_id=organisation_id,
                department_name=employee_schema.department,
            )

        employee_code = employee_schema.employee_code or await self.employeeRepo.generate_employee_code(
            organisation_id
        )

        async with UnitOfWork(self.db):
            user_model = User(
                full_name=employee_schema.full_name,
                email=str(employee_schema.email),
                organisation_id=organisation_id,
                account_type=AccountType.ORGANISATION,
                status=UserStatus.ACTIVE,
            )
            user = await self.userRepo.create(user_model)

            employee_model = Employee(
                user_id=user.id,
                organisation_id=organisation_id,
                employee_code=employee_code,
                department_id=department_id,
                organisation_branch_id=employee_schema.organisation_branch_id,
                designation=employee_schema.designation,
                employee_status=employee_schema.employee_status,
                join_date=employee_schema.join_date,
            )
            employee = await self.employeeRepo.create_employee(employee_model)

            details_model = EmployeeDetails(
                employee_id=employee.id,
                full_name=employee_schema.full_name,
                dob=employee_schema.employee_details.dob,
                gender=employee_schema.employee_details.gender,
                marital_status=employee_schema.employee_details.marital_status,
                address=employee_schema.employee_details.address,
                city=employee_schema.employee_details.city,
                state=employee_schema.employee_details.state,
            )
            await self.employeeRepo.create_employee_details(details_model)

        try:
            await email_service.send_welcome_email(email=user.email)
        except Exception as exc:
            logger.warning("Failed to send welcome email to %s: %s", user.email, exc)
        return employee

    async def create_admin_service(self, organisation_code: str, admin_schema: CreateAdminEmployee):
        organisation_id = await self.organisation_repo.get_organisation_id(organisation_code)
        if not organisation_id:
            raise OraganisationNotFound(organisation_code)

        existing_user = await self.userRepo.get_by_email(user_email=str(admin_schema.email))
        if existing_user:
            raise EmailAlreadyExists()

        department_id = None
        if admin_schema.department:
            department_id = await self.department_repo.get_id_by_name(
                organisation_id=organisation_id,
                department_name=admin_schema.department,
            )

        employee_code = admin_schema.employee_code or await self.employeeRepo.generate_employee_code(
            organisation_id
        )

        async with UnitOfWork(self.db):
            user_model = User(
                full_name=admin_schema.full_name,
                email=str(admin_schema.email),
                organisation_id=organisation_id,
                account_type=AccountType.ORGANISATION,
                status=UserStatus.ACTIVE,
            )
            user = await self.userRepo.create(user_model)

            admin_model = Employee(
                user_id=user.id,
                organisation_id=organisation_id,
                employee_code=employee_code,
                department_id=department_id,
                organisation_branch_id=admin_schema.organisation_branch_id,
                designation=admin_schema.designation,
                employee_status=admin_schema.employee_status,
                join_date=admin_schema.join_date,
            )
            admin = await self.employeeRepo.create_employee(admin_model)

        try:
            await email_service.send_welcome_email(email=user.email)
        except Exception as exc:
            logger.warning("Failed to send welcome email to %s: %s", user.email, exc)
        return admin

    async def create_employee_service_by_organisation_code(
        self,
        organisation_code: str,
        employee_schema: CreateEmployee,
    ):
        organisation_id = await self.organisation_repo.get_organisation_id(organisation_code)
        if not organisation_id:
            raise OraganisationNotFound(organisation_code)

        existing_user = await self.userRepo.get_by_email(user_email=str(employee_schema.email))
        if existing_user:
            raise EmailAlreadyExists()

        employee_code = employee_schema.employee_code or await self.employeeRepo.generate_employee_code(
            organisation_id
        )

        async with UnitOfWork(self.db):
            user_model = User(
                full_name=employee_schema.full_name,
                email=str(employee_schema.email),
                organisation_id=organisation_id,
                account_type=AccountType.ORGANISATION,
                status=UserStatus.ACTIVE,
            )
            user = await self.userRepo.create(user_model)

            employee_model = Employee(
                user_id=user.id,
                organisation_id=organisation_id,
                employee_code=employee_code,
                organisation_branch_id=employee_schema.organisation_branch_id,
                designation=employee_schema.designation,
                employee_status=employee_schema.employee_status,
                join_date=employee_schema.join_date,
            )
            employee = await self.employeeRepo.create_employee(employee_model)

            details_model = EmployeeDetails(
                employee_id=employee.id,
                full_name=employee_schema.full_name,
                dob=employee_schema.employee_details.dob,
                gender=employee_schema.employee_details.gender,
                marital_status=employee_schema.employee_details.marital_status,
                address=employee_schema.employee_details.address,
                city=employee_schema.employee_details.city,
                state=employee_schema.employee_details.state,
            )
            await self.employeeRepo.create_employee_details(details_model)

        return employee

    async def update_employee_service(
        self,
        organisation_id: UUID,
        employeeDetailsSchema: EmployeeDetailsUpdate,
        employee_code: str,
    ):
        existing_employee = await self.employeeRepo.get_employee_by_employee_code(
            organisation_id=organisation_id,
            employee_code=employee_code,
        )
        if not existing_employee or not existing_employee.employee_details:
            raise EmployeeNotFound()

        return await self.employeeRepo.update_employee_details(
            employee_details=existing_employee.employee_details,
            details_update=employeeDetailsSchema,
        )

    async def update_employee_status_service(
        self,
        organisation_id: UUID,
        employee_code: str,
        employee_status_update: EmployeeStatusUpdate,
    ):
        existing_employee = await self.employeeRepo.get_employee_by_employee_code(
            organisation_id=organisation_id,
            employee_code=employee_code,
        )
        if not existing_employee:
            raise EmployeeNotFound()

        return await self.employeeRepo.update_employee_status(
            employee=existing_employee,
            employee_status=employee_status_update.employee_status,
        )

    async def get_employee_service(self, organisation_id: UUID, employee_code: str):
        existing_employee = await self.employeeRepo.get_employee_by_employee_code(
            organisation_id=organisation_id,
            employee_code=employee_code,
        )
        if not existing_employee:
            raise EmployeeNotFound()
        return existing_employee

    async def get_employee_by_empID_service(self, organisation_id: UUID, employee_id: UUID):
        employee = await self.employeeRepo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if not employee:
            raise EmployeeNotFound()

        details = employee.employee_details
        user = employee.user

        return {
            "full_name": user.full_name if user else None,
            "email": user.email if user else None,
            "employee_code": employee.employee_code,
            "department": str(employee.department_id) if employee.department_id else None,
            "organisation_branch_id": employee.organisation_branch_id,
            "designation": employee.designation,
            "join_date": employee.join_date,
            "dob": details.dob if details else None,
            "address": details.address if details else None,
            "city": details.city if details else None,
            "state": details.state if details else None,
            "profile_picture": details.employee_profile_image if details else None,
        }

    async def get_all_employee_service(self, organisation_id: UUID):
        return await self.employeeRepo.get_all_employee(organisation_id=organisation_id)

    async def assign_admin(self, organisation_code: str, employee_code: str):
        organisation_id = await self.organisation_repo.get_organisation_id(organisation_code)
        if not organisation_id:
            raise OraganisationNotFound(organisation_code)

        employee = await self.employeeRepo.get_employee_by_employee_code(
            organisation_id=organisation_id,
            employee_code=employee_code,
        )
        if not employee:
            raise EmployeeNotFound()

        organisation_role_id = await self.organisation_role_repo.get_role(
            organisation_id=organisation_id,
            role_name="ORGANISATION_ADMIN",
        )
        if not organisation_role_id:
            organisation_role_id = await self.organisation_role_repo.get_role(
                organisation_id=organisation_id,
                role_name="Admin",
            )
        if not organisation_role_id:
            raise RoleNotFound("ORGANISATION_ADMIN")

        employee_role = EmployeeRoles(
            employee_id=employee.id,
            organisation_roles_id=organisation_role_id,
        )
        await self.employeeRepo.assign_employee_role(employee_role)
        return employee

    async def remove_admin(self, employee_code: str, organisation_code: str):
        organisation_id = await self.organisation_repo.get_organisation_id(organisation_code)
        if not organisation_id:
            raise OraganisationNotFound(organisation_code)

        employee_id = await self.employeeRepo.check_existing_employee(employee_code, organisation_id)
        if not employee_id:
            raise EmployeeNotFound()

        admin_role_ids = []
        for admin_role_name in ("ORGANISATION_ADMIN", "Admin"):
            role_id = await self.organisation_role_repo.get_role(
                organisation_id=organisation_id,
                role_name=admin_role_name,
            )
            if role_id is not None:
                admin_role_ids.append(role_id)

        if not admin_role_ids:
            raise RoleNotFound("ORGANISATION_ADMIN")

        await self.employeeRepo.remove_specific_employee_roles(
            employee_id=employee_id,
            role_ids=admin_role_ids,
        )
        return True

    async def assign_role_to_employee(
        self,
        employee_code: str,
        organisation_id: UUID,
        organisation_role_name: str,
    ):
        organisation_role_id = await self.organisation_role_repo.get_role(
            organisation_id=organisation_id,
            role_name=organisation_role_name,
        )
        if not organisation_role_id:
            raise RoleNotFound(organisation_role_name)

        employee = await self.employeeRepo.get_employee_by_employee_code(
            organisation_id=organisation_id,
            employee_code=employee_code,
        )
        if not employee:
            raise EmployeeNotFound()

        employee_role = EmployeeRoles(
            employee_id=employee.id,
            organisation_roles_id=organisation_role_id,
        )
        await self.employeeRepo.assign_employee_role(employee_role)
        return employee

    async def create_update_employee_profile_image(
        self,
        employee_id: UUID,
        organisation: UUID,
        image_byte: bytes,
        filename: str,
        content_type: str,
    ):
        employee = await self.employeeRepo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation,
        )
        if not employee:
            raise EmployeeNotFound()
        if not employee.employee_details:
            raise AppException(
                message="Employee details not found",
                status_code=404,
                error_code="EMPLOYEE_DETAILS_NOT_FOUND",
            )

        extension = Path(filename).suffix.lower().lstrip(".")
        if extension not in {"jpg", "jpeg", "png", "webp"}:
            raise AppException(
                message="Unsupported image format",
                status_code=400,
                error_code="UNSUPPORTED_IMAGE_FORMAT",
            )

        image_path = await asyncio.to_thread(
            self.fileService.save_profile_picture,
            organisation_id=organisation,
            employee_code=employee.employee_code,
            captured_at=datetime.now(),
            image_bytes=image_byte,
            extension=extension,
        )

        employee.employee_details.employee_profile_image = image_path
        try:
            self.db.add(employee.employee_details)
            await self.db.commit()
            await self.db.refresh(employee.employee_details)
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Failed to save profile image path to DB: %s", exc)
            raise DatabaseInternalError() from exc

        return {
            "message": "Profile image uploaded successfully",
            "path": image_path,
        }
