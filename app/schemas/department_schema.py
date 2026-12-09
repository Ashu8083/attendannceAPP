from typing import List, Optional
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.enums.departement_status import DepartmentStatusEnum


class DepartmentCreate(BaseModel):
    name: str
    branch_id: Optional[UUID] = None
    department_head: Optional[UUID] = None


class DepartmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    name: str
    branch_id: Optional[UUID] = None
    department_head: Optional[UUID] = None
    department_status: DepartmentStatusEnum


class DepartmentUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("name", "departments"),
    )
    department_status: Optional[DepartmentStatusEnum] = None
    branch_id: Optional[UUID] = None
    department_head: Optional[UUID] = None


class DepartmentDelete(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(validation_alias=AliasChoices("name", "departments"))
    department_status: DepartmentStatusEnum = DepartmentStatusEnum.DELETED


class ListOfDepartment(BaseModel):
    departments: List[DepartmentResponse]
