from fastapi import APIRouter, Depends, Security
from fastapi.security import HTTPBearer
from pydantic import EmailStr

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_employee_service
from app.schemas.employee_schema import CreateEmployeeDetails
from app.service.employee_services import EmployeeService

damage_router = APIRouter(prefix="/damage_controll", tags=["DamageController"])
bearer_scheme = HTTPBearer()


@damage_router.post(
    "/add-exiting-employee",
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def add_employee_to_organisation(
    organisation_code: str,
    user_email: EmailStr,
    employee_details: CreateEmployeeDetails,
    credentials=Security(bearer_scheme),
    employee_service: EmployeeService = Depends(get_employee_service),
):
    return await employee_service.add_existing_user_to_organisation(
        organisation_code=organisation_code,
        user_email=user_email,
        employee_detail_schema=employee_details,
    )


@damage_router.post(
    "/generate-employee-code",
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def generate_employee_code(
    organisation_code: str,
    credentials=Security(bearer_scheme),
    employee_service: EmployeeService = Depends(get_employee_service),
) -> str:
    return await employee_service.generate_employee_code(organisation_code)
