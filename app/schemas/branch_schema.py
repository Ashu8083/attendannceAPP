import uuid

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.enums.organissation_status_enums import OrganizationStatus


class CreateBranch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    branch_name: str = Field(..., min_length=1, max_length=80)
    address: str = Field(..., min_length=1, max_length=80)
    city: str = Field(..., min_length=1, max_length=80)
    state: str = Field(..., min_length=1, max_length=80)
    zip_code: str = Field(..., min_length=1, max_length=80)
    longitude: float | None = None
    latitude: float | None = None
    geofencing: int = Field(default=100, ge=0)
    grace_period: int = Field(default=0, ge=0)
    total_number_of_paid_leaves: int = Field(default=2, ge=0)
    is_verified: bool = False
    status: OrganizationStatus = OrganizationStatus.ACTIVE


class BranchResponse(BaseModel):
    id: uuid.UUID
    branch_name: str
    organisation_id: uuid.UUID
    address: str
    city: str
    state: str
    zip_code: str
    longitude: float | None = None
    latitude: float | None = None
    geofencing: int
    grace_period: int
    total_number_of_paid_leaves: int
    is_verified: bool
    status: OrganizationStatus

    model_config = ConfigDict(from_attributes=True)


class UpdateBranch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    branch_name: str | None = Field(default=None, min_length=1, max_length=80)
    address: str | None = Field(default=None, min_length=1, max_length=80)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    state: str | None = Field(default=None, min_length=1, max_length=80)
    zip_code: str | None = Field(default=None, min_length=1, max_length=80)
    longitude: float | None = None
    latitude: float | None = None
    geofencing: int | None = Field(default=None, ge=0)
    grace_period: int | None = Field(default=None, ge=0)
    total_number_of_paid_leaves: int | None = Field(
        default=None,
        ge=0,
        validation_alias=AliasChoices(
            "total_number_of_paid_leaves",
            "total_number_paid_leaves",
        ),
    )
    is_verified: bool | None = None
    status: OrganizationStatus | None = None


class BranchStatusUpdate(BaseModel):
    status: OrganizationStatus


class BranchVerificationUpdate(BaseModel):
    is_verified: bool = True


class BranchGeofenceUpdate(BaseModel):
    longitude: float | None = None
    latitude: float | None = None
    geofencing: int | None = Field(default=None, ge=0)
    grace_period: int | None = Field(default=None, ge=0)


class SearchFilters(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    branch_name: str | None = None
    organisation_id: uuid.UUID | None = None
    city: str | None = None
    state: str | None = None
    is_verified: bool | None = None
    status: OrganizationStatus | None = None


class BranchOverviewResponse(BaseModel):
    branch: BranchResponse
    total_employees: int
    active_employees: int
    total_departments: int
    total_teams: int
    total_shifts: int
