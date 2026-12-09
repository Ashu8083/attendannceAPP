import uuid
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.enums.permission_scop import PermissionScopEnumUpdate


class CreateRoleSchema(BaseModel):
    name: str
    description: str


class CreatePermision(BaseModel):
    name: str
    description: str
    scope: PermissionScopEnumUpdate
    assignable: bool


class CreateListOfPermissions(BaseModel):
    permissions: list[CreatePermision]


class CreateRolePermision(BaseModel):
    role_id: uuid.UUID
    permission_id: uuid.UUID


class UpadteRolerPermision(BaseModel):
    name: str | None = None
    description: str | None = None


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    organisation_id: uuid.UUID
    name: str = Field(validation_alias=AliasChoices("role_name", "name"))
    description: str | None = None


class PermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    description: str | None = None


class ListOFPermissions(BaseModel):
    permissions: list[CreatePermision]


class SystemRoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role_name: str
    description: str | None = None


class OrganisationRoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    name: str = Field(validation_alias=AliasChoices("role_name", "name"))
    description: str | None = None
