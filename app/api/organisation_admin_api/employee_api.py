from fastapi import APIRouter, Depends, Request, Security
from fastapi.security import HTTPBearer

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_employee_service
from app.enums.employee_status import EmployeeStatus
from app.exceptions.custom_exception import PermissionDenied
from app.schemas.employee_schema import (
    CreateEmployee,
    EmployeeDetailsResponce,
    EmployeeDetailsUpdate,
    EmployeeResponse,
    EmployeeStatusUpdate,
)
from app.service.employee_services import EmployeeService

employee_router = APIRouter(prefix="/employees", tags=["employees"])
bearer_scheme = HTTPBearer()


def _require_org_id(request: Request):
    org_id = request.state.auth.organisation_id
    if org_id is None:
        raise PermissionDenied()
    return org_id


def _serialize_employee(employee) -> EmployeeResponse:
    details = employee.employee_details
    user = employee.user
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


@employee_router.get(
    "/create-employee-employeecode",
    dependencies=[Depends(PermissionChecker("employee.create", "ORGANISATION"))],
)
async def create_employee_code(
    request: Request,
    credentials=Security(bearer_scheme),
    employee_service: EmployeeService = Depends(get_employee_service),
):
    return await employee_service.generate_employee_code_by_organisation_id(
        oranisation_id=_require_org_id(request)
    )


@employee_router.post(
    "/create-employee",
    response_model=EmployeeResponse,
    dependencies=[Depends(PermissionChecker("employee.create", "ORGANISATION"))],
)
async def create_employee(
    data: CreateEmployee,
    request: Request,
    credentials=Security(bearer_scheme),
    employee_service: EmployeeService = Depends(get_employee_service),
):
    org_id = _require_org_id(request)
    employee = await employee_service.create_employee_service(
        organisation_id=org_id,
        employee_schema=data,
    )
    return await employee_service.get_employee_by_empID_service(
        organisation_id=org_id,
        employee_id=employee.id,
    )


@employee_router.get(
    "/get-employee",
    response_model=EmployeeResponse,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_employee(
    employee_code: str,
    request: Request,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    employee = await employee_service.get_employee_service(
        organisation_id=_require_org_id(request),
        employee_code=employee_code,
    )
    return _serialize_employee(employee)


@employee_router.put(
    "/update-employee-details/{employee_code}",
    response_model=EmployeeDetailsResponce,
    dependencies=[Depends(PermissionChecker("employee.update", "ORGANISATION"))],
)
async def update_employee(
    employee_code: str,
    employee_data: EmployeeDetailsUpdate,
    request: Request,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    updated_details = await employee_service.update_employee_service(
        organisation_id=_require_org_id(request),
        employeeDetailsSchema=employee_data,
        employee_code=employee_code,
    )
    return EmployeeDetailsResponce.model_validate(updated_details)


@employee_router.put(
    "/update-employee-status/{employee_code}",
    response_model=EmployeeResponse,
    dependencies=[Depends(PermissionChecker("employee.update", "ORGANISATION"))],
)
async def update_employee_status(
    employee_code: str,
    request: Request,
    employee_data: EmployeeStatusUpdate,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    employee = await employee_service.update_employee_status_service(
        organisation_id=_require_org_id(request),
        employee_status_update=employee_data,
        employee_code=employee_code,
    )
    return _serialize_employee(employee)


@employee_router.delete(
    "/delete-employee/{employee_code}",
    dependencies=[Depends(PermissionChecker("employee.delete", "ORGANISATION"))],
)
async def delete_employee(
    employee_code: str,
    request: Request,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    await employee_service.update_employee_status_service(
        organisation_id=_require_org_id(request),
        employee_code=employee_code,
        employee_status_update=EmployeeStatusUpdate(employee_status=EmployeeStatus.DELETE),
    )
    return {"message": "Employee deleted successfully", "employee_code": employee_code}


@employee_router.get(
    "/get-all-employees",
    response_model=list[EmployeeResponse],
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_employee_service_all(
    request: Request,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    employees = await employee_service.get_all_employee_service(
        organisation_id=_require_org_id(request)
    )
    return [_serialize_employee(emp) for emp in employees]


@employee_router.post(
    "/assign-role-to-employee",
    response_model=EmployeeResponse,
    dependencies=[Depends(PermissionChecker("role.manager", "ORGANISATION"))],
)
async def assign_role_to_employee(
    request: Request,
    employee_code: str,
    role_name: str,
    credentials=Security(bearer_scheme),
    employee_service: EmployeeService = Depends(get_employee_service),
):
    employee = await employee_service.assign_role_to_employee(
        organisation_id=_require_org_id(request),
        employee_code=employee_code,
        organisation_role_name=role_name,
    )
    return _serialize_employee(employee)
