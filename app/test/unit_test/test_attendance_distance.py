import asyncio
import uuid
from datetime import date, time
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi import Request

from app.auth.auth_cntx import AuthContext
from app.dependancy.auth_dependency import get_current_auth
from app.dependancy.service_dependancy import get_attendance_service
from app.enums.attandance_status import AttendanceStatus
from app.enums.work_mode import WorkMode
from app.exceptions.custom_exception import (
    EmployeeNotInOfficePremises,
    OfficeLocationNotConfigured,
)
from app.helperFunction.locationcheker import calculate_distance_meters
from app.main import app
from app.models.attendance_record_model import Attendance
from app.repo.attendance_evidance_repo import AttendanceEvidenceRepo
from app.repo.attendance_record_repo import AttendanceRepo
from app.repo.employee_face_repo import EmployeeFaceRepo
from app.repo.employee_repo import EmployeeRepo
from app.schemas.attendance_schema import OfficeDistanceResponse
from app.service.attendance_service import AttendanceService
from app.utils.file_storage_service import FileService


def _make_employee(
    org_id: uuid.UUID,
    work_mode: WorkMode = WorkMode.WFO,
    branch_coords: tuple[float | None, float | None, int | None] | None = (12.9716, 77.5946, 150),
    org_coords: tuple[float | None, float | None, int | None] = (28.6139, 77.2090, 100),
):
    emp = MagicMock()
    emp.id = uuid.uuid4()
    emp.employee_code = "EMP001"
    emp.work_mode = work_mode
    emp.organisation_branch_id = uuid.uuid4() if branch_coords else None

    if branch_coords is not None:
        branch = MagicMock()
        branch.id = emp.organisation_branch_id
        branch.branch_name = "Bengaluru HQ"
        branch.latitude, branch.longitude, branch.geofencing = branch_coords
        emp.branch = branch
    else:
        emp.branch = None

    org = MagicMock()
    org.id = org_id
    org.latitude, org.longitude, org.allowed_radius = org_coords
    emp.organisation = org
    return emp


def _make_attendance_service(
    employee_repo=None,
    attendance_record_repo=None,
    attendance_evidence_repo=None,
    employee_face_repo=None,
    file_service=None,
) -> AttendanceService:
    db = MagicMock()
    db.in_transaction.return_value = False
    db.begin = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    return AttendanceService(
        attendance_record_repo=attendance_record_repo or AsyncMock(spec=AttendanceRepo),
        attendance_evidence_repo=attendance_evidence_repo or AsyncMock(spec=AttendanceEvidenceRepo),
        employee_repo=employee_repo or AsyncMock(spec=EmployeeRepo),
        db=db,
        file_service=file_service or MagicMock(spec=FileService),
        employee_face_repo=employee_face_repo or AsyncMock(spec=EmployeeFaceRepo),
    )


def _call_attendance_api(
    method: str,
    path: str,
    org_id: uuid.UUID,
    employee_id: uuid.UUID,
    mock_service: AsyncMock,
    params: dict | None = None,
    files: dict | None = None,
):
    async def _override_auth(request: Request):
        auth = AuthContext(
            user_id=uuid.uuid4(),
            organisation_id=org_id,
            system_role="ORGANISATION",
            employee_id=employee_id,
        )
        request.state.auth = auth
        return auth

    app.dependency_overrides[get_current_auth] = _override_auth
    app.dependency_overrides[get_attendance_service] = lambda: mock_service

    async def _call():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            return await client.request(
                method,
                path,
                params=params,
                files=files,
                headers={"Authorization": "Bearer test-token"},
            )

    try:
        return asyncio.run(_call())
    finally:
        app.dependency_overrides.clear()


def test_calculate_distance_meters_and_invalid_coords():
    same_point = calculate_distance_meters(12.9716, 77.5946, 12.9716, 77.5946)
    assert same_point == 0.0

    # ~1.1 km north
    nearby = calculate_distance_meters(12.9716, 77.5946, 12.9816, 77.5946)
    assert 1000 < nearby < 1200

    with pytest.raises(ValueError):
        calculate_distance_meters(95.0, 77.5946, 12.9716, 77.5946)

    with pytest.raises(ValueError):
        calculate_distance_meters(12.9716, 77.5946, float("nan"), 77.5946)


def test_get_employee_distance_uses_branch_and_falls_back_to_org():
    org_id = uuid.uuid4()
    employee_repo = AsyncMock(spec=EmployeeRepo)
    service = _make_attendance_service(employee_repo=employee_repo)

    branch_emp = _make_employee(org_id, branch_coords=(12.9716, 77.5946, 150))
    employee_repo.get_employee_by_employee_id.return_value = branch_emp

    res_near = asyncio.run(
        service.get_employee_distance_from_office(
            employee_id=branch_emp.id,
            organisation_id=org_id,
            employee_latitude=12.9716,
            employee_longitude=77.5946,
        )
    )
    assert res_near.distance_meters == 0.0
    assert res_near.distance_kilometers == 0.0
    assert res_near.within_geofence is True
    assert res_near.location_source == "branch"
    assert res_near.allowed_radius_meters == 150
    assert res_near.branch_name == "Bengaluru HQ"

    res_far = asyncio.run(
        service.get_employee_distance_from_office(
            employee_id=branch_emp.id,
            organisation_id=org_id,
            employee_latitude=12.9816,
            employee_longitude=77.5946,
        )
    )
    assert res_far.distance_meters > 1000
    assert res_far.distance_kilometers > 1.0
    assert res_far.within_geofence is False

    org_fallback_emp = _make_employee(
        org_id,
        branch_coords=(None, None, 100),
        org_coords=(28.6139, 77.2090, 200),
    )
    employee_repo.get_employee_by_employee_id.return_value = org_fallback_emp
    res_org = asyncio.run(
        service.get_employee_distance_from_office(
            employee_id=org_fallback_emp.id,
            organisation_id=org_id,
            employee_latitude=28.6139,
            employee_longitude=77.2090,
        )
    )
    assert res_org.location_source == "organisation"
    assert res_org.allowed_radius_meters == 200
    assert res_org.within_geofence is True


def test_get_employee_distance_raises_when_office_coords_missing():
    org_id = uuid.uuid4()
    employee_repo = AsyncMock(spec=EmployeeRepo)
    service = _make_attendance_service(employee_repo=employee_repo)

    emp = _make_employee(
        org_id,
        branch_coords=(None, None, 100),
        org_coords=(None, None, 100),
    )
    employee_repo.get_employee_by_employee_id.return_value = emp

    with pytest.raises(OfficeLocationNotConfigured) as exc_info:
        asyncio.run(
            service.get_employee_distance_from_office(
                employee_id=emp.id,
                organisation_id=org_id,
                employee_latitude=12.9716,
                employee_longitude=77.5946,
            )
        )
    assert exc_info.value.status_code == 400
    assert exc_info.value.error_code == "OFFICE_LOCATION_NOT_CONFIGURED"


@patch("app.service.attendance_service.arcface_match", return_value=(0.9, True))
@patch("app.service.attendance_service.extract_face_embedding_db", return_value=[0.1])
def test_punch_in_and_out_attach_distance_and_reject_outside_geofence(
    _mock_extract,
    _mock_match,
):
    org_id = uuid.uuid4()
    employee_repo = AsyncMock(spec=EmployeeRepo)
    attendance_repo = AsyncMock(spec=AttendanceRepo)
    evidence_repo = AsyncMock(spec=AttendanceEvidenceRepo)
    face_repo = AsyncMock(spec=EmployeeFaceRepo)
    file_service = MagicMock(spec=FileService)
    file_service.save_attendance_image.return_value = "organisations/test.jpg"

    emp = _make_employee(org_id, work_mode=WorkMode.WFO, branch_coords=(12.9716, 77.5946, 150))
    employee_repo.get_employee_by_employee_id.return_value = emp
    attendance_repo.get_today_punch_in.return_value = None
    attendance_repo.get_today_punch_out.return_value = None
    face_repo.get_embedding_by_employee_id.return_value = [0.1]

    created_record = Attendance(
        id=uuid.uuid4(),
        organisation_id=org_id,
        employee_id=emp.id,
        branches=emp.organisation_branch_id,
        work_mode=WorkMode.WFO,
        attendance_date=date.today(),
        punchin_time=time(9, 30),
        is_punchin=True,
        status=AttendanceStatus.PRESENT,
    )
    attendance_repo.create.return_value = created_record
    attendance_repo.get_employee_today_attendance.return_value = None
    attendance_repo.flush_update.return_value = created_record

    service = _make_attendance_service(
        employee_repo=employee_repo,
        attendance_record_repo=attendance_repo,
        attendance_evidence_repo=evidence_repo,
        employee_face_repo=face_repo,
        file_service=file_service,
    )

    with pytest.raises(EmployeeNotInOfficePremises) as exc_info:
        asyncio.run(
            service.punch_in_attendance(
                face_image=b"img",
                employee_latitude=12.9816,
                employee_longitude=77.5946,
                employee_id=emp.id,
                organisation_id=org_id,
            )
        )
    assert exc_info.value.status_code == 403
    assert exc_info.value.error_code == "OUT_OF_OFFICE_PREMISES"
    assert "m away from office" in exc_info.value.message
    assert "150m" in exc_info.value.message

    in_att, _ = asyncio.run(
        service.punch_in_attendance(
            face_image=b"img",
            employee_latitude=12.9720,
            employee_longitude=77.5946,
            employee_id=emp.id,
            organisation_id=org_id,
        )
    )
    assert 40.0 < in_att.distance_from_office_meters < 50.0

    attendance_repo.get_employee_today_attendance.return_value = created_record
    out_att, _ = asyncio.run(
        service.punch_out_attendance(
            face_image=b"img",
            employee_latitude=12.9725,
            employee_longitude=77.5946,
            organisation_id=org_id,
            employee_id=emp.id,
        )
    )
    assert 95.0 < out_att.distance_from_office_meters < 105.0


def test_attendance_distance_and_punch_routes():
    org_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    mock_service = AsyncMock(spec=AttendanceService)

    mock_service.get_employee_distance_from_office.return_value = OfficeDistanceResponse(
        distance_meters=44.25,
        distance_kilometers=0.044,
        allowed_radius_meters=150,
        within_geofence=True,
        work_mode=WorkMode.WFO,
        location_source="branch",
        branch_id=uuid.uuid4(),
        branch_name="Bengaluru HQ",
        office_latitude=12.9716,
        office_longitude=77.5946,
    )
    dist_resp = _call_attendance_api(
        "GET",
        "/employee/attendance/distance",
        org_id=org_id,
        employee_id=employee_id,
        mock_service=mock_service,
        params={"employee_latitude": 12.9720, "employee_longitude": 77.5946},
    )
    assert dist_resp.status_code == 200
    assert dist_resp.json()["data"]["distance_meters"] == 44.25
    assert dist_resp.json()["data"]["within_geofence"] is True

    att_in = MagicMock()
    att_in.punchin_time = time(9, 15)
    att_in.punchout_time = None
    att_in.distance_from_office_meters = 44.25
    mock_service.get_today_employee_attendance.return_value = None
    mock_service.punch_in_attendance.return_value = (att_in, "uploads/in.jpg")

    in_resp = _call_attendance_api(
        "POST",
        "/employee/attendance/punch-in",
        org_id=org_id,
        employee_id=employee_id,
        mock_service=mock_service,
        params={"employee_latitude": 12.9720, "employee_longitude": 77.5946},
        files={"face_image": ("face.jpg", b"jpegdata", "image/jpeg")},
    )
    assert in_resp.status_code == 201
    assert in_resp.json()["data"]["distance_meters"] == 44.25
    assert in_resp.json()["data"]["distance_kilometers"] == 0.044

    existing_in = MagicMock()
    existing_in.is_punchout = False
    mock_service.get_today_employee_attendance.return_value = existing_in
    att_out = MagicMock()
    att_out.punchin_time = time(9, 15)
    att_out.punchout_time = time(18, 15)
    att_out.distance_from_office_meters = 99.5
    mock_service.punch_out_attendance.return_value = (att_out, "uploads/out.jpg")

    out_resp = _call_attendance_api(
        "POST",
        "/employee/attendance/punch-out",
        org_id=org_id,
        employee_id=employee_id,
        mock_service=mock_service,
        params={"employee_latitude": 12.9725, "employee_longitude": 77.5946},
        files={"face_image": ("face.jpg", b"jpegdata", "image/jpeg")},
    )
    assert out_resp.status_code == 200
    assert out_resp.json()["data"]["distance_meters"] == 99.5
    assert out_resp.json()["data"]["distance_kilometers"] == 0.1

    mock_service.get_today_employee_attendance.return_value = None
    mock_service.punch_in_attendance.side_effect = EmployeeNotInOfficePremises(
        distance_meters=512.34,
        allowed_radius=150,
    )
    far_resp = _call_attendance_api(
        "POST",
        "/employee/attendance/punch-in",
        org_id=org_id,
        employee_id=employee_id,
        mock_service=mock_service,
        params={"employee_latitude": 12.9800, "employee_longitude": 77.5946},
        files={"face_image": ("face.jpg", b"jpegdata", "image/jpeg")},
    )
    assert far_resp.status_code == 403
    assert far_resp.json()["error"]["code"] == "OUT_OF_OFFICE_PREMISES"
    assert "512.34m" in far_resp.json()["error"]["message"]
