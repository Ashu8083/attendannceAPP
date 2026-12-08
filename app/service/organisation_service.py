import re
import uuid

from app.models.organisations import Organisation
from app.repo.organisation_repo import OrganisationRepo
from app.schemas.organisation_schema import (
    CreateOrganisation,
    OrganisationDetailsUpdate,
    OrganisationUpdateStatus,
    UpdateOrganisationSubscription,
)
from app.service.role_services.defult_role_permission import DefaultRolePermissionService


class OrganisationService:
    def __init__(
        self,
        organisationrepo: OrganisationRepo,
        defultOrganisationRole: DefaultRolePermissionService,
    ):
        self.organisationRepo = organisationrepo
        self.defultOrganisationRole = defultOrganisationRole

    def generate_organissation_code(self, org_name: str) -> str:
        prefix = re.sub(r"[^A-Za-z]", "", org_name)[:3].upper()
        unique_part = str(uuid.uuid4()).replace("-", "")[:6].upper()
        return f"{prefix}-{unique_part}"

    async def create_oranisation(self, data: CreateOrganisation):
        existing_org = await self.organisationRepo.get_by_email(data.organisation_email)
        if existing_org:
            raise ValueError("Organisation already exists")

        code = self.generate_organissation_code(data.organisation_name)
        org_model = Organisation(
            name=data.organisation_name,
            organisation_code=code,
            organisation_email=data.organisation_email,
            status=data.organisation_status,
            phone_number=data.organisation_phone,
            address=data.organisation_address,
        )
        organisation = await self.organisationRepo.create(org_model)
        defult_role_permission = await self.defultOrganisationRole.create_default_roles(
            organisation_id=organisation.id
        )
        return organisation, defult_role_permission

    async def get_organisation(self, organisation_code: str):
        return await self.organisationRepo.get_by_code(organisation_code)

    async def get_organisation_id(self, organisation_code: str):
        return await self.organisationRepo.get_organisation_id(
            organisation_code=organisation_code
        )

    async def update_organisation(
        self,
        organisation_code: str,
        data: OrganisationDetailsUpdate | OrganisationUpdateStatus,
    ):
        organisation = await self.organisationRepo.get_by_code(organisation_code)
        if not organisation:
            raise ValueError("Organisation not found")
        return await self.organisationRepo.update(organisation, data)

    async def update_organisation_subscription(
        self,
        organisation_code: str,
        data: UpdateOrganisationSubscription,
    ):
        return None
