import asyncio
import uuid
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import Request

from app.auth.auth_cntx import AuthContext
from app.dependancy.auth_dependency import get_current_auth
from app.dependancy.service_dependancy import get_branch_service
from app.enums.organissation_status_enums import OrganizationStatus
from app.exceptions.custom_exception import (
    BranchAlreadyExists,
    BranchNotFound,
    OraganisationNotFound,
)
from app.main import app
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
from app.service.branch_service import BranchService


def _sample_branch_payload() -> CreateBranch:
    return CreateBranch(
        branch_name="  Bengaluru HQ  ",
        address=" 100 MG Road ",
        city=" Bengaluru ",
        state=" Karnataka ",
        zip_code=" 560001 ",
        longitude=77.5946,
        latitude=12.9716,
        geofencing=150,
        grace_period=10,
        total_number_of_paid_leaves=12,
        is_verified=True,
        status=OrganizationStatus.ACTIVE,
    )


def _sample_branch_model(
    organisation_id: uuid.UUID,
    branch_id: uuid.UUID | None = None,
    branch_name: str = "Bengaluru HQ",
    status: OrganizationStatus = OrganizationStatus.ACTIVE,
    is_verified: bool = True,
) -> Branch:
    return Branch(
        id=branch_id or uuid.uuid4(),
        branch_name=branch_name,
        organisation_id=organisation_id,
        address="100 MG Road",
        city="Bengaluru",
        state="Karnataka",
        zip_code="560001",
        longitude=77.5946,
        latitude=12.9716,
        geofencing=150,
        grace_period=10,
        total_number_of_paid_leaves=12,
        is_verified=is_verified,
        status=status,
    )


def _request_branch_api(
    method: str,
    path: str,
    org_id: uuid.UUID,
    mock_service: AsyncMock,
    json: dict | None = None,
    params: dict | None = None,
):
    async def _override_auth(request: Request):
        auth = AuthContext(
            user_id=uuid.uuid4(),
            organisation_id=org_id,
            system_role="ORGANISATION",
            permissions={"branch.manage"},
        )
        request.state.auth = auth
        return auth

    app.dependency_overrides[get_current_auth] = _override_auth
    app.dependency_overrides[get_branch_service] = lambda: mock_service

    async def _call():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            return await client.request(method, path, json=json, params=params)

    try:
        return asyncio.run(_call())
    finally:
        app.dependency_overrides.clear()


def test_create_branch_service_success():
    org_id = uuid.uuid4()
    branch_repo = AsyncMock(spec=BranchRepo)
    organisation_repo = AsyncMock(spec=OrganisationRepo)

    organisation_repo.check_organisation.return_value = org_id
    branch_repo.get_branch_by_name.return_value = None
    expected_branch = _sample_branch_model(org_id)
    branch_repo.create_branch.return_value = expected_branch

    service = BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)
    created = asyncio.run(service.create_branch(org_id, _sample_branch_payload()))

    assert created.id == expected_branch.id
    assert created.branch_name == "Bengaluru HQ"
    assert created.organisation_id == org_id
    organisation_repo.check_organisation.assert_awaited_once_with(org_id)
    branch_repo.get_branch_by_name.assert_awaited_once_with(
        branch_name="Bengaluru HQ",
        organisation_id=org_id,
    )
    persisted_arg = branch_repo.create_branch.await_args.args[0]
    assert isinstance(persisted_arg, Branch)
    assert persisted_arg.organisation_id == org_id
    assert persisted_arg.branch_name == "Bengaluru HQ"
    assert persisted_arg.address == "100 MG Road"


def test_create_branch_service_organisation_not_found():
    org_id = uuid.uuid4()
    branch_repo = AsyncMock(spec=BranchRepo)
    organisation_repo = AsyncMock(spec=OrganisationRepo)
    organisation_repo.check_organisation.return_value = None

    service = BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)
    with pytest.raises(OraganisationNotFound) as exc_info:
        asyncio.run(service.create_branch(org_id, _sample_branch_payload()))

    assert exc_info.value.status_code == 404
    branch_repo.create_branch.assert_not_awaited()


def test_create_branch_service_duplicate_name():
    org_id = uuid.uuid4()
    branch_repo = AsyncMock(spec=BranchRepo)
    organisation_repo = AsyncMock(spec=OrganisationRepo)
    organisation_repo.check_organisation.return_value = org_id
    branch_repo.get_branch_by_name.return_value = _sample_branch_model(org_id)

    service = BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)
    with pytest.raises(BranchAlreadyExists) as exc_info:
        asyncio.run(service.create_branch(org_id, _sample_branch_payload()))

    assert exc_info.value.status_code == 409
    assert exc_info.value.error_code == "BRANCH_ALREADY_EXISTS"
    branch_repo.create_branch.assert_not_awaited()


def test_get_branch_by_id_rejects_other_organisation():
    org_id = uuid.uuid4()
    other_org_id = uuid.uuid4()
    branch_id = uuid.uuid4()
    branch_repo = AsyncMock(spec=BranchRepo)
    organisation_repo = AsyncMock(spec=OrganisationRepo)
    branch_repo.get_branch_by_id.return_value = _sample_branch_model(
        other_org_id,
        branch_id=branch_id,
    )

    service = BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)
    with pytest.raises(BranchNotFound) as exc_info:
        asyncio.run(service.get_branch_by_id(org_id, branch_id))

    assert exc_info.value.status_code == 404


def test_get_all_branches_enforces_authenticated_organisation():
    org_id = uuid.uuid4()
    spoofed_org_id = uuid.uuid4()
    branch_repo = AsyncMock(spec=BranchRepo)
    organisation_repo = AsyncMock(spec=OrganisationRepo)
    organisation_repo.check_organisation.return_value = org_id
    expected = [_sample_branch_model(org_id)]
    branch_repo.get_branch_by_filter.return_value = expected

    service = BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)
    branches = asyncio.run(
        service.get_all_branches(
            org_id,
            SearchFilters(organisation_id=spoofed_org_id, city="Bengaluru"),
        )
    )

    assert branches == expected
    applied_filters = branch_repo.get_branch_by_filter.await_args.args[0]
    assert applied_filters.organisation_id == org_id
    assert applied_filters.city == "Bengaluru"


def test_update_branch_supports_paid_leaves_alias_and_duplicate_check():
    org_id = uuid.uuid4()
    branch = _sample_branch_model(org_id)
    branch_repo = AsyncMock(spec=BranchRepo)
    organisation_repo = AsyncMock(spec=OrganisationRepo)
    branch_repo.get_branch_by_id.return_value = branch
    branch_repo.get_branch_by_name.return_value = None
    branch_repo.update_branch.return_value = branch

    update_payload = UpdateBranch(
        branch_name="Mumbai HQ",
        total_number_paid_leaves=18,
    )
    assert update_payload.model_dump(exclude_unset=True) == {
        "branch_name": "Mumbai HQ",
        "total_number_of_paid_leaves": 18,
    }

    service = BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)
    updated = asyncio.run(service.update_branch(org_id, branch.id, update_payload))

    assert updated is branch
    branch_repo.update_branch.assert_awaited_once_with(branch, update_payload)

    branch_repo.get_branch_by_name.return_value = _sample_branch_model(
        org_id,
        branch_name="Mumbai HQ",
    )
    with pytest.raises(BranchAlreadyExists):
        asyncio.run(service.update_branch(org_id, branch.id, update_payload))


def test_soft_delete_restore_verify_geofence_and_overview_service():
    org_id = uuid.uuid4()
    branch = _sample_branch_model(org_id)
    branch_repo = AsyncMock(spec=BranchRepo)
    organisation_repo = AsyncMock(spec=OrganisationRepo)
    branch_repo.get_branch_by_id.return_value = branch
    branch_repo.update_branch_status.return_value = branch
    branch_repo.update_branch.return_value = branch
    branch_repo.get_branch_overview_counts.return_value = {
        "total_employees": 15,
        "active_employees": 12,
        "total_departments": 3,
        "total_teams": 4,
        "total_shifts": 2,
    }

    service = BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)

    asyncio.run(service.soft_delete_branch(org_id, branch.id))
    branch_repo.update_branch_status.assert_awaited_with(branch, OrganizationStatus.SUSPENDED)

    asyncio.run(service.restore_branch(org_id, branch.id))
    branch_repo.update_branch_status.assert_awaited_with(branch, OrganizationStatus.ACTIVE)

    asyncio.run(
        service.update_branch_status(
            org_id,
            branch.id,
            BranchStatusUpdate(status=OrganizationStatus.SUSPENDED),
        )
    )
    branch_repo.update_branch_status.assert_awaited_with(branch, OrganizationStatus.SUSPENDED)

    verify_schema = BranchVerificationUpdate(is_verified=True)
    asyncio.run(service.verify_branch(org_id, branch.id, verify_schema))
    branch_repo.update_branch.assert_awaited_with(branch, verify_schema)

    geo_schema = BranchGeofenceUpdate(geofencing=250, grace_period=15)
    asyncio.run(service.update_branch_geofencing(org_id, branch.id, geo_schema))
    branch_repo.update_branch.assert_awaited_with(branch, geo_schema)

    overview = asyncio.run(service.get_branch_overview(org_id, branch.id))
    assert overview.total_employees == 15
    assert overview.active_employees == 12
    assert overview.total_departments == 3
    assert overview.branch.id == branch.id


def test_create_branch_route_success():
    org_id = uuid.uuid4()
    created_branch = _sample_branch_model(org_id)
    mock_service = AsyncMock(spec=BranchService)
    mock_service.create_branch.return_value = created_branch

    response = _request_branch_api(
        "POST",
        "/branch/create-branch",
        org_id=org_id,
        mock_service=mock_service,
        json={
            "branch_name": "Bengaluru HQ",
            "address": "100 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "zip_code": "560001",
            "longitude": 77.5946,
            "latitude": 12.9716,
            "geofencing": 150,
            "grace_period": 10,
            "total_number_of_paid_leaves": 12,
            "is_verified": True,
            "status": "ACTIVE",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Branch created successfully"
    assert body["data"]["id"] == str(created_branch.id)
    assert body["data"]["organisation_id"] == str(org_id)


def test_create_branch_route_duplicate_returns_409():
    org_id = uuid.uuid4()
    mock_service = AsyncMock(spec=BranchService)
    mock_service.create_branch.side_effect = BranchAlreadyExists("Bengaluru HQ")

    response = _request_branch_api(
        "POST",
        "/branch/create-branch",
        org_id=org_id,
        mock_service=mock_service,
        json={
            "branch_name": "Bengaluru HQ",
            "address": "100 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "zip_code": "560001",
        },
    )

    assert response.status_code == 409
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "BRANCH_ALREADY_EXISTS"


def test_create_branch_route_rejects_blank_name():
    org_id = uuid.uuid4()
    mock_service = AsyncMock(spec=BranchService)

    response = _request_branch_api(
        "POST",
        "/branch/create-branch",
        org_id=org_id,
        mock_service=mock_service,
        json={
            "branch_name": "   ",
            "address": "100 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "zip_code": "560001",
        },
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"
    mock_service.create_branch.assert_not_awaited()


def test_branch_management_routes_crud_and_actions():
    org_id = uuid.uuid4()
    branch_id = uuid.uuid4()
    active_branch = _sample_branch_model(org_id, branch_id=branch_id)
    suspended_branch = _sample_branch_model(
        org_id,
        branch_id=branch_id,
        status=OrganizationStatus.SUSPENDED,
    )

    mock_service = AsyncMock(spec=BranchService)
    mock_service.get_all_branches.return_value = [active_branch]
    mock_service.get_branch_by_id.return_value = active_branch
    mock_service.update_branch.return_value = active_branch
    mock_service.update_branch_status.return_value = suspended_branch
    mock_service.verify_branch.return_value = active_branch
    mock_service.update_branch_geofencing.return_value = active_branch
    mock_service.restore_branch.return_value = active_branch
    mock_service.soft_delete_branch.return_value = suspended_branch
    mock_service.get_branch_overview.return_value = BranchOverviewResponse(
        branch=BranchResponse.model_validate(active_branch),
        total_employees=10,
        active_employees=9,
        total_departments=2,
        total_teams=3,
        total_shifts=1,
    )

    list_resp = _request_branch_api(
        "GET",
        "/branch/get-all-branches",
        org_id=org_id,
        mock_service=mock_service,
        params={"city": "Bengaluru", "status": "ACTIVE"},
    )
    assert list_resp.status_code == 200
    assert len(list_resp.json()["data"]) == 1

    get_resp = _request_branch_api(
        "GET",
        f"/branch/get-branch/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["id"] == str(branch_id)

    overview_resp = _request_branch_api(
        "GET",
        f"/branch/overview/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
    )
    assert overview_resp.status_code == 200
    assert overview_resp.json()["data"]["total_employees"] == 10

    update_resp = _request_branch_api(
        "PUT",
        f"/branch/update-branch/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
        json={"city": "Pune", "grace_period": 15},
    )
    assert update_resp.status_code == 200

    status_resp = _request_branch_api(
        "PATCH",
        f"/branch/update-branch-status/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
        json={"status": "SUSPENDED"},
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["data"]["status"] == "SUSPENDED"

    verify_resp = _request_branch_api(
        "PATCH",
        f"/branch/verify-branch/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
        json={"is_verified": True},
    )
    assert verify_resp.status_code == 200

    geo_resp = _request_branch_api(
        "PATCH",
        f"/branch/update-geofencing/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
        json={"geofencing": 200, "grace_period": 5},
    )
    assert geo_resp.status_code == 200

    delete_resp = _request_branch_api(
        "DELETE",
        f"/branch/delete-branch/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
    )
    assert delete_resp.status_code == 200
    assert delete_resp.json()["data"]["status"] == "SUSPENDED"

    restore_resp = _request_branch_api(
        "PATCH",
        f"/branch/restore-branch/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
    )
    assert restore_resp.status_code == 200
    assert restore_resp.json()["data"]["status"] == "ACTIVE"

    mock_service.get_branch_by_id.side_effect = BranchNotFound(str(branch_id))
    not_found_resp = _request_branch_api(
        "GET",
        f"/branch/get-branch/{branch_id}",
        org_id=org_id,
        mock_service=mock_service,
    )
    assert not_found_resp.status_code == 404
    assert not_found_resp.json()["error"]["code"] == "BRANCH_NOT_FOUND"
