from fastapi import APIRouter, Depends, Request

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_department_service
from app.exceptions.custom_exception import PermissionDenied
from app.schemas.department_schema import (
    DepartmentCreate,
    DepartmentResponse,
    ListOfDepartment,
)
from app.service.department_service import DepartmentService

department_router = APIRouter(prefix="/department", tags=["department"])


def _require_org_id(request: Request):
    org_id = request.state.auth.organisation_id
    if org_id is None:
        raise PermissionDenied()
    return org_id


@department_router.get(
    "/get-department/{department_name}",
    response_model=DepartmentResponse,
    dependencies=[Depends(PermissionChecker("department", "ORGANISATION"))],
)
async def get_departments(
    request: Request,
    department_name: str,
    department_service: DepartmentService = Depends(get_department_service),
):
    return await department_service.get_department(
        department_name,
        organisation_id=_require_org_id(request),
    )


@department_router.post(
    "/create-department",
    response_model=DepartmentResponse,
    dependencies=[Depends(PermissionChecker("department", "ORGANISATION"))],
)
async def create_department(
    request: Request,
    department_schema: DepartmentCreate,
    department_service: DepartmentService = Depends(get_department_service),
):
    return await department_service.create_department(
        department_schema,
        organisation_id=_require_org_id(request),
    )


@department_router.put(
    "/department",
    response_model=DepartmentResponse,
    dependencies=[Depends(PermissionChecker("department", "ORGANISATION"))],
)
async def soft_delete_department(
    request: Request,
    department_name: str,
    department_service: DepartmentService = Depends(get_department_service),
):
    return await department_service.soft_delete_department(
        department_name,
        organisation_id=_require_org_id(request),
    )


@department_router.get(
    "/get-all-department",
    response_model=ListOfDepartment,
    dependencies=[Depends(PermissionChecker("department", "ORGANISATION"))],
)
async def get_all_departments(
    request: Request,
    department_service: DepartmentService = Depends(get_department_service),
):
    departments = await department_service.get_all_department(
        organisation_id=_require_org_id(request)
    )
    return ListOfDepartment(
        departments=[DepartmentResponse.model_validate(dept) for dept in departments]
    )
