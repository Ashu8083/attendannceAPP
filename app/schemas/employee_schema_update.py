from datetime import date
import uuid

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.enums.employee_status import EmployeeStatus


class EmployeeCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    full_name: str
    email: str

    department_id: int
    team_id: uuid.UUID
    organisation_branch_id: uuid.UUID = Field(
        validation_alias=AliasChoices("organisation_branch_id", "organization_branch_id")
    )
    role_id: uuid.UUID

    supervisor: uuid.UUID
    employee_status: EmployeeStatus

    shift_id: int
    join_date: date


class EmployeeUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    full_name: str | None = None
    email: str | None = None

    department_id: int | None = None
    team_id: uuid.UUID | None = None
    organisation_branch_id: uuid.UUID | None = Field(
        default=None,
        validation_alias=AliasChoices("organisation_branch_id", "organization_branch_id"),
    )

    supervisor: uuid.UUID | None = None
    employee_status: EmployeeStatus | None = None

    shift_id: int | None = None
    join_date: date | None = None


class EmployeeSearchFilter(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    full_name: str | None = None
    email: str | None = None
    department_id: int | None = None
    team_id: uuid.UUID | None = None
    organisation_branch_id: uuid.UUID | None = Field(
        default=None,
        validation_alias=AliasChoices("organisation_branch_id", "organization_branch_id"),
    )
    supervisor: uuid.UUID | None = None
    employee_code: str | None = None



class FillEmployeeDetails(BaseModel):

    full_name: str
    dob : date
    gender : str
    marital_status : str
    street : str
    city : str
    state : str

class EmployeeDetailsUpdate(BaseModel):

    full_name : str |None = None
    dob: date |None = None
    gender: str |None = None
    marital_status: str |None = None
    street: str |None = None
    city: str |None = None
    state: str |None = None










