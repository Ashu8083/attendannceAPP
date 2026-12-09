from datetime import timedelta
import re
import uuid

from app.enums.subcription_type import (
    SubscriptionDuratioORG,
    SubscriptionStatusORG,
    SubscriptionTypeORG,
)
from app.exceptions.custom_exception import OraganisationNotFound, OrganisationAlreadyExists
from app.models.organisations import Organisation
from app.models.subcription_model import Subscription
from app.repo.organisation_repo import OrganisationRepo
from app.repo.subscription_repo import SubscriptionRepo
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
        subscription_repo: SubscriptionRepo | None = None,
    ):
        self.organisationRepo = organisationrepo
        self.defultOrganisationRole = defultOrganisationRole
        self.subscription_repo = subscription_repo

    def generate_organissation_code(self, org_name: str) -> str:
        prefix = re.sub(r"[^A-Za-z]", "", org_name)[:3].upper()
        unique_part = str(uuid.uuid4()).replace("-", "")[:6].upper()
        return f"{prefix}-{unique_part}"

    async def create_oranisation(self, data: CreateOrganisation):
        existing_org = await self.organisationRepo.get_by_email(data.organisation_email)
        if existing_org:
            raise OrganisationAlreadyExists(data.organisation_email)

        code = data.organisation_code or self.generate_organissation_code(data.organisation_name)
        existing_code = await self.organisationRepo.get_by_code(code)
        if existing_code:
            raise OrganisationAlreadyExists(code)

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
        organisation = await self.organisationRepo.get_by_code(organisation_code)
        if not organisation:
            raise OraganisationNotFound(organisation_code)
        return organisation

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
            raise OraganisationNotFound(organisation_code)
        return await self.organisationRepo.update(organisation, data)

    async def update_organisation_subscription(
        self,
        organisation_code: str,
        data: UpdateOrganisationSubscription,
    ):
        organisation = await self.organisationRepo.get_by_code(organisation_code)
        if not organisation:
            raise OraganisationNotFound(organisation_code)

        if self.subscription_repo is not None:
            sub_input = data.organisation_subscription_mode
            sub_type = sub_input.subscription_type or SubscriptionTypeORG.BASIC
            start_dt = sub_input.starting_date
            end_dt = start_dt + timedelta(days=365)

            existing = await self.subscription_repo.get_subscribe(organisation.id)
            if existing:
                existing.subscription_type = sub_type
                existing.starting_date = start_dt
                existing.ending_date = end_dt
                existing.subscription_status = SubscriptionStatusORG.ACTIVE
                await self.subscription_repo.update_organisation_subscription(existing)
            else:
                new_sub = Subscription(
                    organisation_id=organisation.id,
                    subscription_type=sub_type,
                    starting_date=start_dt,
                    ending_date=end_dt,
                    subscription_duration=SubscriptionDuratioORG.YEARLY,
                    subscription_status=SubscriptionStatusORG.ACTIVE,
                )
                await self.subscription_repo.create_subscription(new_sub)

        return organisation
