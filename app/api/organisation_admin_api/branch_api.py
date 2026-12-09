from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status

from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_branch_service
from app.models.branches import Branch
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
from app.service.branch_service import BranchService

branch_router = APIRouter(prefix="/branch", tags=["branch"])


def _branch_json_response(
    branch: Branch,
    message: str,
    status_code: int = status.HTTP_200_OK,
) -> CommonJSONResponse:
    return CommonJSONResponse(
        content=BranchResponse.model_validate(branch),
        status_code=status_code,
        message=message,
    )


@branch_router.post(
    "/create-branch",
    response_model=BranchResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_branch(
    request: Request,
    branch_data: CreateBranch,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.create_branch(
        organisation_id=request.state.auth.organisation_id,
        branch_data=branch_data,
    )
    return _branch_json_response(
        branch,
        message="Branch created successfully",
        status_code=status.HTTP_201_CREATED,
    )


@branch_router.get(
    "/get-all-branches",
    response_model=List[BranchResponse],
    status_code=status.HTTP_200_OK,
)
async def get_all_branches(
    request: Request,
    filters: SearchFilters = Depends(),
    branch_service: BranchService = Depends(get_branch_service),
):
    branches = await branch_service.get_all_branches(
        organisation_id=request.state.auth.organisation_id,
        filters=filters,
    )
    return CommonJSONResponse(
        content=[BranchResponse.model_validate(branch) for branch in branches],
        status_code=status.HTTP_200_OK,
        message="Branches retrieved successfully",
    )


@branch_router.get(
    "/get-branch/{branch_id}",
    response_model=BranchResponse,
    status_code=status.HTTP_200_OK,
)
async def get_branch(
    request: Request,
    branch_id: UUID,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.get_branch_by_id(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
    )
    return _branch_json_response(branch, message="Branch retrieved successfully")


@branch_router.get(
    "/overview/{branch_id}",
    response_model=BranchOverviewResponse,
    status_code=status.HTTP_200_OK,
)
async def get_branch_overview(
    request: Request,
    branch_id: UUID,
    branch_service: BranchService = Depends(get_branch_service),
):
    overview = await branch_service.get_branch_overview(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
    )
    return CommonJSONResponse(
        content=overview,
        status_code=status.HTTP_200_OK,
        message="Branch overview retrieved successfully",
    )


@branch_router.put(
    "/update-branch/{branch_id}",
    response_model=BranchResponse,
    status_code=status.HTTP_200_OK,
)
async def update_branch(
    request: Request,
    branch_id: UUID,
    update_data: UpdateBranch,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.update_branch(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
        update_data=update_data,
    )
    return _branch_json_response(branch, message="Branch updated successfully")


@branch_router.patch(
    "/update-branch-status/{branch_id}",
    response_model=BranchResponse,
    status_code=status.HTTP_200_OK,
)
async def update_branch_status(
    request: Request,
    branch_id: UUID,
    status_data: BranchStatusUpdate,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.update_branch_status(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
        status_data=status_data,
    )
    return _branch_json_response(branch, message="Branch status updated successfully")


@branch_router.patch(
    "/verify-branch/{branch_id}",
    response_model=BranchResponse,
    status_code=status.HTTP_200_OK,
)
async def verify_branch(
    request: Request,
    branch_id: UUID,
    verification_data: BranchVerificationUpdate,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.verify_branch(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
        verification_data=verification_data,
    )
    return _branch_json_response(branch, message="Branch verification updated successfully")


@branch_router.patch(
    "/update-geofencing/{branch_id}",
    response_model=BranchResponse,
    status_code=status.HTTP_200_OK,
)
async def update_branch_geofencing(
    request: Request,
    branch_id: UUID,
    geofence_data: BranchGeofenceUpdate,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.update_branch_geofencing(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
        geofence_data=geofence_data,
    )
    return _branch_json_response(branch, message="Branch geofencing updated successfully")


@branch_router.patch(
    "/restore-branch/{branch_id}",
    response_model=BranchResponse,
    status_code=status.HTTP_200_OK,
)
async def restore_branch(
    request: Request,
    branch_id: UUID,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.restore_branch(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
    )
    return _branch_json_response(branch, message="Branch restored successfully")


@branch_router.delete(
    "/delete-branch/{branch_id}",
    response_model=BranchResponse,
    status_code=status.HTTP_200_OK,
)
async def soft_delete_branch(
    request: Request,
    branch_id: UUID,
    branch_service: BranchService = Depends(get_branch_service),
):
    branch = await branch_service.soft_delete_branch(
        organisation_id=request.state.auth.organisation_id,
        branch_id=branch_id,
    )
    return _branch_json_response(branch, message="Branch soft-deleted successfully")
