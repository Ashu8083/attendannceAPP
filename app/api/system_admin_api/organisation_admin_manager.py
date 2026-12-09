from fastapi import APIRouter, Depends

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_employee_service
from app.schemas.employee_schema import (
    CreateAdminEmployee,
    CreateEmployee,
    EmployeeResponse,
)
from app.service.employee_services import EmployeeService

admin_employee_route = APIRouter(
    prefix="/organisation_admin",
    tags=["Organisation Admin"],
)


def _to_employee_response(employee) -> EmployeeResponse:
    details = getattr(employee, "employee_details", None)
    user = getattr(employee, "user", None)
    return EmployeeResponse(
        full_name=user.full_name if user else None,
        email=user.email if user else None,
        employee_code=employee.employee_code,
        department=str(employee.department_id) if employee.department_id else None,
        designation=employee.designation,
        organisation_branch_id=employee.organisation_branch_id,
        join_date=employee.join_date,
        dob=details.dob if details else None,
        address=details.address if details else None,
        city=details.city if details else None,
        state=details.state if details else None,
        profile_picture=details.employee_profile_image if details else None,
    )


@admin_employee_route.post(
    "/create-organisation-admin/{organisation_code}",
    response_model=EmployeeResponse,
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def create_organisation_admin(
    admin_schema: CreateAdminEmployee,
    organisation_code: str,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    admin = await employee_service.create_admin_service(
        organisation_code=organisation_code,
        admin_schema=admin_schema,
    )
    return _to_employee_response(admin)


@admin_employee_route.put(
    "/assign-admin/{organisation_code}",
    response_model=EmployeeResponse,
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def assign_admin(
    employee_code: str,
    organisation_code: str,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    admin = await employee_service.assign_admin(organisation_code, employee_code)
    return _to_employee_response(admin)


@admin_employee_route.post(
    "/create-employee-existing-user/{organisation_code}",
    response_model=EmployeeResponse,
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def create_employee(
    organisation_code: str,
    employee: CreateEmployee,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    created = await employee_service.create_employee_service_by_organisation_code(
        organisation_code=organisation_code,
        employee_schema=employee,
    )
    return await employee_service.get_employee_by_empID_service(
        organisation_id=created.organisation_id,
        employee_id=created.id,
    )
