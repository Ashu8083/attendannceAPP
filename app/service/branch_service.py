from typing import List
from uuid import UUID

from app.core.logging_config import logger
from app.enums.organissation_status_enums import OrganizationStatus
from app.exceptions.custom_exception import (
    BranchAlreadyExists,
    BranchNotFound,
    OraganisationNotFound,
)
from app.models.branches import Branch
from app.repo.branch_repo import BranchRepo
from app.repo.organisation_repo import OrganisationRepo
from app.schemas.branch_schema import (
    BranchGeofenceUpdate,
    BranchOverviewResponse,
    BranchResponse,
    BranchStatusUpdate,
    BranchVerificationUpdate,
    CreateBranch,
    SearchFilters,
    UpdateBranch,
)


class BranchService:
    """Business logic for creating, updating, soft-deleting, and managing organisation branches."""

    def __init__(
        self,
        branch_repo: BranchRepo,
        organisation_repo: OrganisationRepo,
    ):
        self.branch_repo = branch_repo
        self.organisation_repo = organisation_repo

    async def _get_org_branch(self, organisation_id: UUID, branch_id: UUID) -> Branch:
        branch = await self.branch_repo.get_branch_by_id(
            branch_id=branch_id,
            organisation_id=organisation_id,
        )
        if not branch or branch.organisation_id != organisation_id:
            raise BranchNotFound(str(branch_id))
        return branch

    async def create_branch(
        self,
        organisation_id: UUID,
        branch_data: CreateBranch,
    ) -> Branch:
        """Validate organisation and uniqueness, then create and persist a new branch."""
        org_exists = await self.organisation_repo.check_organisation(organisation_id)
        if not org_exists:
            raise OraganisationNotFound(str(organisation_id))

        normalized_name = branch_data.branch_name.strip()
        existing_branch = await self.branch_repo.get_branch_by_name(
            branch_name=normalized_name,
            organisation_id=organisation_id,
        )
        if existing_branch:
            raise BranchAlreadyExists(normalized_name)

        branch = Branch(
            branch_name=normalized_name,
            organisation_id=organisation_id,
            address=branch_data.address.strip(),
            city=branch_data.city.strip(),
            state=branch_data.state.strip(),
            zip_code=branch_data.zip_code.strip(),
            longitude=branch_data.longitude,
            latitude=branch_data.latitude,
            geofencing=branch_data.geofencing,
            grace_period=branch_data.grace_period,
            total_number_of_paid_leaves=branch_data.total_number_of_paid_leaves,
            is_verified=branch_data.is_verified,
            status=branch_data.status,
        )
        created_branch = await self.branch_repo.create_branch(branch)
        logger.info(
            "Branch %s (%s) created for organisation %s",
            created_branch.branch_name,
            created_branch.id,
            organisation_id,
        )
        return created_branch

    async def get_branch_by_id(self, organisation_id: UUID, branch_id: UUID) -> Branch:
        """Fetch a single branch belonging to the organisation."""
        return await self._get_org_branch(organisation_id, branch_id)

    async def get_all_branches(
        self,
        organisation_id: UUID,
        filters: SearchFilters | None = None,
    ) -> List[Branch]:
        """List/filter branches scoped to the authenticated organisation."""
        org_exists = await self.organisation_repo.check_organisation(organisation_id)
        if not org_exists:
            raise OraganisationNotFound(str(organisation_id))

        effective_filters = (
            filters.model_copy(update={"organisation_id": organisation_id})
            if filters is not None
            else SearchFilters(organisation_id=organisation_id)
        )
        return await self.branch_repo.get_branch_by_filter(effective_filters)

    async def update_branch(
        self,
        organisation_id: UUID,
        branch_id: UUID,
        update_data: UpdateBranch,
    ) -> Branch:
        """Partially update branch fields while enforcing per-organisation name uniqueness."""
        branch = await self._get_org_branch(organisation_id, branch_id)

        if (
            update_data.branch_name is not None
            and update_data.branch_name.lower() != branch.branch_name.lower()
        ):
            duplicate = await self.branch_repo.get_branch_by_name(
                branch_name=update_data.branch_name,
                organisation_id=organisation_id,
            )
            if duplicate and duplicate.id != branch.id:
                raise BranchAlreadyExists(update_data.branch_name)

        updated = await self.branch_repo.update_branch(branch, update_data)
        logger.info("Branch %s updated for organisation %s", branch.id, organisation_id)
        return updated

    async def update_branch_status(
        self,
        organisation_id: UUID,
        branch_id: UUID,
        status_data: BranchStatusUpdate,
    ) -> Branch:
        """Activate or suspend a branch."""
        branch = await self._get_org_branch(organisation_id, branch_id)
        updated = await self.branch_repo.update_branch_status(branch, status_data.status)
        logger.info(
            "Branch %s status changed to %s for organisation %s",
            branch.id,
            status_data.status.value,
            organisation_id,
        )
        return updated

    async def soft_delete_branch(self, organisation_id: UUID, branch_id: UUID) -> Branch:
        """Soft-delete a branch by marking its status SUSPENDED."""
        branch = await self._get_org_branch(organisation_id, branch_id)
        updated = await self.branch_repo.update_branch_status(
            branch,
            OrganizationStatus.SUSPENDED,
        )
        logger.info("Branch %s soft-deleted (SUSPENDED) for organisation %s", branch.id, organisation_id)
        return updated

    async def restore_branch(self, organisation_id: UUID, branch_id: UUID) -> Branch:
        """Restore a soft-deleted/suspended branch back to ACTIVE."""
        branch = await self._get_org_branch(organisation_id, branch_id)
        updated = await self.branch_repo.update_branch_status(
            branch,
            OrganizationStatus.ACTIVE,
        )
        logger.info("Branch %s restored (ACTIVE) for organisation %s", branch.id, organisation_id)
        return updated

    async def verify_branch(
        self,
        organisation_id: UUID,
        branch_id: UUID,
        verification_data: BranchVerificationUpdate,
    ) -> Branch:
        """Mark a branch verified or unverified."""
        branch = await self._get_org_branch(organisation_id, branch_id)
        updated = await self.branch_repo.update_branch(branch, verification_data)
        logger.info(
            "Branch %s verification set to %s for organisation %s",
            branch.id,
            verification_data.is_verified,
            organisation_id,
        )
        return updated

    async def update_branch_geofencing(
        self,
        organisation_id: UUID,
        branch_id: UUID,
        geofence_data: BranchGeofenceUpdate,
    ) -> Branch:
        """Update branch coordinates, geofencing radius, and attendance grace period."""
        branch = await self._get_org_branch(organisation_id, branch_id)
        updated = await self.branch_repo.update_branch(branch, geofence_data)
        logger.info(
            "Branch %s geofencing updated for organisation %s",
            branch.id,
            organisation_id,
        )
        return updated

    async def get_branch_overview(
        self,
        organisation_id: UUID,
        branch_id: UUID,
    ) -> BranchOverviewResponse:
        """Return branch details along with linked entity counts."""
        branch = await self._get_org_branch(organisation_id, branch_id)
        counts = await self.branch_repo.get_branch_overview_counts(branch.id)
        return BranchOverviewResponse(
            branch=BranchResponse.model_validate(branch),
            **counts,
        )
