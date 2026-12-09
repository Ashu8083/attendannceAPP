from typing import Optional
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.enums.organissation_status_enums import OrganizationStatus
from app.enums.subcription_type import SubscriptionTypeORG
from app.schemas.subscription_schema import SubscriptionCreate


class CreateOrganisation(BaseModel):
    organisation_name: str
    organisation_code: str
    organisation_email: str
    organisation_status: OrganizationStatus
    organisation_phone: str
    organisation_address: str


class OrganisationResponse(BaseModel):
    organisation_name: str
    organisation_code: str
    organisation_status: OrganizationStatus
    subscription_type: Optional[SubscriptionTypeORG] = None


class OrganisationUpdateStatus(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("name", "organisation_name"),
    )
    status: OrganizationStatus = Field(
        validation_alias=AliasChoices("status", "organisation_status"),
    )


class OrganisationDetailsUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("name", "organisation_name"),
    )
    status: Optional[OrganizationStatus] = Field(
        default=None,
        validation_alias=AliasChoices("status", "organisation_status", "organisation_staus"),
    )


class OrganisationDetailsResponse(BaseModel):
    id: Optional[UUID] = None
    name: str
    organisation_code: str
    organisation_email: str
    address: str
    phone_number: str
    number_of_employee: int
    status: OrganizationStatus

    model_config = ConfigDict(from_attributes=True)


class OrganisationNameResponse(BaseModel):
    name: str
    model_config = ConfigDict(from_attributes=True)


class UpdateOrganisationSubscription(BaseModel):
    organisation_code: str
    organisation_subscription_mode: SubscriptionCreate
