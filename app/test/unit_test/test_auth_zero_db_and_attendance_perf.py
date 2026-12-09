import asyncio
import uuid
from datetime import date, time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from starlette.requests import Request

from app.auth.auth_cntx import AuthContext
from app.dependancy.auth_dependency import get_current_auth
from app.enums.attandance_status import AttendanceStatus
from app.enums.scops import AccountType
from app.enums.work_mode import WorkMode
from app.exceptions.custom_exception import (
    FaceNotFound,
    TodayAttendanceAlreadyTaken,
    TokenInValid,
)
from app.models.attendance_record_model import Attendance
from app.repo.attendance_evidance_repo import AttendanceEvidenceRepo
from app.repo.attendance_record_repo import AttendanceRepo
from app.repo.employee_face_repo import EmployeeFaceRepo
from app.repo.employee_repo import EmployeeRepo
from app.security.jwt_handler import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.service.attendance_service import AttendanceService
from app.service.auth_service import AuthService
from app.utils.file_storage_service import FileService


def _fake_request() -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/employee/attendance/distance",
        "headers": [],
    }
    return Request(scope)


def test_get_current_auth_uses_zero_db_calls_for_stateless_access_token():
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    token = create_access_token(
        user_id=user_id,
        user_role=AccountType.ORGANISATION,
        organisation_id=org_id,
        employee_id=employee_id,
        permissions=["attendance.punch", "employee.view"],
    )
    payload = decode_token(token)
    assert payload["permissions"] == ["attendance.punch", "employee.view"]

    request = _fake_request()
    creds = SimpleNamespace(credentials=token)

    with patch("app.dependancy.auth_dependency.AsyncSessionLocal") as session_cls:
        auth = asyncio.run(get_current_auth(request=request, credentials=creds))
        session_cls.assert_not_called()

    assert isinstance(auth, AuthContext)
    assert auth.user_id == user_id
    assert auth.organisation_id == org_id
    assert auth.employee_id == employee_id
    assert auth.system_role == "ORGANISATION"
    assert auth.permissions == {"attendance.punch", "employee.view"}
    assert request.state.auth is auth


def test_get_current_auth_rejects_refresh_token_without_opening_db():
    _, refresh_tok = create_refresh_token(
        user_id=uuid.uuid4(),
        user_role=AccountType.ORGANISATION,
        organisation_id=uuid.uuid4(),
    )
    request = _fake_request()
    creds = SimpleNamespace(credentials=refresh_tok)

    with patch("app.dependancy.auth_dependency.AsyncSessionLocal") as session_cls:
        with pytest.raises(TokenInValid):
            asyncio.run(get_current_auth(request=request, credentials=creds))
        session_cls.assert_not_called()


def test_get_current_auth_falls_back_to_db_for_legacy_token_without_permissions():
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    legacy_token = create_access_token(
        user_id=user_id,
        user_role=AccountType.ORGANISATION,
        organisation_id=org_id,
        employee_id=employee_id,
    )
    expected = AuthContext(
        user_id=user_id,
        organisation_id=org_id,
        system_role="ORGANISATION",
        employee_id=employee_id,
        permissions={"employee.view"},
    )
    fake_session = AsyncMock()
    session_cm = AsyncMock()
    session_cm.__aenter__.return_value = fake_session
    session_cm.__aexit__.return_value = None

    request = _fake_request()
    creds = SimpleNamespace(credentials=legacy_token)

    with (
        patch("app.dependancy.auth_dependency.AsyncSessionLocal", return_value=session_cm) as session_cls,
        patch.object(AuthService, "verify_access_token", new=AsyncMock(return_value=expected)) as verify_mock,
    ):
        auth = asyncio.run(get_current_auth(request=request, credentials=creds))
        session_cls.assert_called_once()
        verify_mock.assert_awaited_once_with(legacy_token)

    assert auth == expected
    assert request.state.auth is expected


def _build_emp(org_id: uuid.UUID, emp_id: uuid.UUID):
    branch_id = uuid.uuid4()
    branch = SimpleNamespace(
        id=branch_id,
        branch_name="HQ",
        latitude=12.9716,
        longitude=77.5946,
        geofencing=200,
    )
    org = SimpleNamespace(latitude=12.9716, longitude=77.5946, allowed_radius=200)
    return SimpleNamespace(
        id=emp_id,
        employee_code="EMP001",
        organisation_branch_id=branch_id,
        work_mode=WorkMode.WFO,
        branch=branch,
        organisation=org,
    )


@patch("app.service.attendance_service.arcface_match", return_value=(0.91, 0.99))
@patch("app.service.attendance_service.extract_face_embedding_db", return_value=[0.1, 0.2])
@patch("app.service.attendance_service.get_distance", return_value=12.0)
def test_punch_in_and_out_skip_duplicate_attendance_queries_when_preloaded(
    _mock_dist,
    _mock_extract,
    _mock_match,
):
    org_id = uuid.uuid4()
    emp_id = uuid.uuid4()
    emp = _build_emp(org_id, emp_id)

    employee_repo = AsyncMock(spec=EmployeeRepo)
    employee_repo.get_employee_by_employee_id.return_value = emp

    attendance_repo = AsyncMock(spec=AttendanceRepo)
    created_att = Attendance(
        id=uuid.uuid4(),
        organisation_id=org_id,
        employee_id=emp_id,
        branches=emp.organisation_branch_id,
        work_mode=WorkMode.WFO,
        attendance_date=date.today(),
        punchin_time=time(9, 0),
        is_punchin=True,
        is_punchout=False,
        status=AttendanceStatus.PRESENT,
    )
    attendance_repo.create.return_value = created_att
    attendance_repo.flush_update.return_value = created_att

    evidence_repo = AsyncMock(spec=AttendanceEvidenceRepo)
    face_repo = AsyncMock(spec=EmployeeFaceRepo)
    face_repo.get_embedding_by_employee_id.return_value = [0.1, 0.2]
    file_service = MagicMock(spec=FileService)
    file_service.save_attendance_image.return_value = "org/emp/in.jpg"

    service = AttendanceService(
        attendance_record_repo=attendance_repo,
        attendance_evidence_repo=evidence_repo,
        employee_repo=employee_repo,
        db=AsyncMock(),
        file_service=file_service,
        employee_face_repo=face_repo,
    )

    att_in, _ = asyncio.run(
        service.punch_in_attendance(
            face_image=b"img",
            employee_latitude=12.9716,
            employee_longitude=77.5946,
            employee_id=emp_id,
            organisation_id=org_id,
            existing_today=None,
        )
    )
    assert att_in is created_att
    attendance_repo.get_employee_today_attendance.assert_not_awaited()
    attendance_repo.get_today_punch_in.assert_not_awaited()

    att_out, _ = asyncio.run(
        service.punch_out_attendance(
            face_image=b"img",
            employee_latitude=12.9716,
            employee_longitude=77.5946,
            organisation_id=org_id,
            employee_id=emp_id,
            existing_today=created_att,
        )
    )
    assert att_out is created_att
    attendance_repo.get_employee_today_attendance.assert_not_awaited()
    attendance_repo.get_today_punch_out.assert_not_awaited()


@patch("app.service.attendance_service.get_distance", return_value=12.0)
def test_punch_in_checks_face_existence_before_running_embedding_extraction(_mock_dist):
    org_id = uuid.uuid4()
    emp_id = uuid.uuid4()
    emp = _build_emp(org_id, emp_id)

    employee_repo = AsyncMock(spec=EmployeeRepo)
    employee_repo.get_employee_by_employee_id.return_value = emp
    attendance_repo = AsyncMock(spec=AttendanceRepo)
    attendance_repo.get_employee_today_attendance.return_value = None
    face_repo = AsyncMock(spec=EmployeeFaceRepo)
    face_repo.get_embedding_by_employee_id.return_value = None

    service = AttendanceService(
        attendance_record_repo=attendance_repo,
        attendance_evidence_repo=AsyncMock(spec=AttendanceEvidenceRepo),
        employee_repo=employee_repo,
        db=AsyncMock(),
        file_service=MagicMock(spec=FileService),
        employee_face_repo=face_repo,
    )

    with patch("app.service.attendance_service.extract_face_embedding_db") as extract_mock:
        with pytest.raises(FaceNotFound):
            asyncio.run(
                service.punch_in_attendance(
                    face_image=b"img",
                    employee_latitude=12.9716,
                    employee_longitude=77.5946,
                    employee_id=emp_id,
                    organisation_id=org_id,
                )
            )
        extract_mock.assert_not_called()

    attendance_repo.get_employee_today_attendance.assert_awaited_once()
    attendance_repo.get_today_punch_in.assert_not_awaited()


@patch("app.service.attendance_service.get_distance", return_value=12.0)
def test_punch_out_already_punched_out_raises_conflict(_mock_dist):
    org_id = uuid.uuid4()
    emp_id = uuid.uuid4()
    emp = _build_emp(org_id, emp_id)

    employee_repo = AsyncMock(spec=EmployeeRepo)
    employee_repo.get_employee_by_employee_id.return_value = emp
    attendance_repo = AsyncMock(spec=AttendanceRepo)
    attendance_repo.get_employee_today_attendance.return_value = Attendance(
        id=uuid.uuid4(),
        organisation_id=org_id,
        employee_id=emp_id,
        attendance_date=date.today(),
        is_punchin=True,
        is_punchout=True,
        status=AttendanceStatus.PRESENT,
    )

    service = AttendanceService(
        attendance_record_repo=attendance_repo,
        attendance_evidence_repo=AsyncMock(spec=AttendanceEvidenceRepo),
        employee_repo=employee_repo,
        db=AsyncMock(),
        file_service=MagicMock(spec=FileService),
        employee_face_repo=AsyncMock(spec=EmployeeFaceRepo),
    )

    with pytest.raises(TodayAttendanceAlreadyTaken):
        asyncio.run(
            service.punch_out_attendance(
                face_image=b"img",
                employee_latitude=12.9716,
                employee_longitude=77.5946,
                organisation_id=org_id,
                employee_id=emp_id,
            )
        )
    attendance_repo.get_today_punch_out.assert_not_awaited()
