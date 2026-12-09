import asyncio
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace
import uuid
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient
import pytest

from app.auth.auth_cntx import AuthContext
from app.auth.permission_check import PermissionChecker
from app.db.UnitOfWork import UnitOfWork
from app.dependancy.service_dependancy import get_department_service
from app.enums.attandance_status import TypeAttendance
from app.enums.departement_status import DepartmentStatusEnum
from app.enums.device_type_enum import DeviceType
from app.enums.leave_status import LeaveStatus
from app.enums.permission_scop import PermissionScopEnumUpdate
from app.enums.salary_component_enum import SalaryComponentEnum
from app.enums.scops import AccountType
from app.enums.token_schema import TokenSchema
from app.enums.user_status_enums import UserStatus
from app.exceptions.custom_exception import (
    AccessTokenExpired,
    AttendanceNotFound,
    BranchNotFound,
    FaceDoseNotMatch,
    FaceNotFound,
    PermissionAlreadyExist,
    PermissionDenied,
    PermissionNotFound,
    RoleAlreadyExist,
    RoleNotFound,
    RolePermissionNotFound,
    TokenInValid,
)
from app.exceptions.exception import AppException
from app.face_model.face_matcher import arcface_match
from app.face_model.file_upload import delete_static_file
from app.helperFunction.date_parser import parse_flexible_date
from app.main import app
from app.models.attendance_log_model import AttendanceLog
from app.models.attendance_record_model import Attendance
from app.models.department_model import DepartmentModel
from app.models.employee_role import EmployeeRoles
from app.models.leave_record_model import LeaveRequest
from app.models.organisation_calendar import OrganisationCalendar
from app.schemas.leave_request_schema import LeaveCreate
from app.schemas.role_schema import CreatePermision, ListOFPermissions
from app.schemas.shift_schema import ShiftCreate
from app.schemas.userdevice_schema import UserDeviceCreate
from app.security.jwt_handler import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.service.attendance_service import AttendanceService
from app.service.department_service import DepartmentService
from app.service.leave_service import LeaveService
from app.service.role_services.organisation_role_permission_service import (
    OrganisationRolePermissionService,
)
from app.service.shift_service import ShiftService
from app.service.user_device_service import UserDeviceAndTokenService
from app.tasks.payroll_worker import calculate_salary, create_payslip
from app.utils.loacl_storage_implementation import LocalFileService


def test_exceptions_instantiation_and_base_message():
    base = AppException("custom error", status_code=400, error_code="CUSTOM")
    assert str(base) == "custom error"

    assert RoleAlreadyExist().status_code == 409
    assert RoleNotFound("HR").message == "Role not found with HR"
    assert RoleNotFound().message == "Role not found"
    assert RolePermissionNotFound().status_code == 404
    assert PermissionAlreadyExist().error_code == "PERMISSION_ALREADY_EXISTS"
    assert PermissionNotFound("x").error_code == "PERMISSION_NOT_FOUND"
    assert AttendanceNotFound().message == "Attendance record not found"
    assert TokenInValid().status_code == 401
    assert TokenInValid().error_code == "TOKEN_INVALID"
    assert AccessTokenExpired().error_code == "ACCESS_TOKEN_EXPIRED"
    assert PermissionDenied().status_code == 403
    assert FaceDoseNotMatch().status_code == 401
    assert FaceDoseNotMatch().error_code == "FACE_MISMATCH"


def test_permission_checker_scope_and_wildcard():
    checker_org = PermissionChecker("employee.view", "ORGANISATION")
    checker_sys = PermissionChecker("organisation.create", "SYSTEM")

    org_req = SimpleNamespace(
        state=SimpleNamespace(
            auth=AuthContext(
                user_id=uuid.uuid4(),
                organisation_id=uuid.uuid4(),
                employee_id=uuid.uuid4(),
                system_role="ORGANISATION",
                permissions={"employee.view"},
            )
        )
    )
    asyncio.run(checker_org(org_req))

    with pytest.raises(PermissionDenied):
        asyncio.run(checker_sys(org_req))

    wildcard_req = SimpleNamespace(
        state=SimpleNamespace(
            auth=AuthContext(
                user_id=uuid.uuid4(),
                organisation_id=uuid.uuid4(),
                employee_id=uuid.uuid4(),
                system_role="ORGANISATION",
                permissions={"*"},
            )
        )
    )
    asyncio.run(checker_org(wildcard_req))

    missing_req = SimpleNamespace(state=SimpleNamespace())
    with pytest.raises(TokenInValid):
        asyncio.run(checker_org(missing_req))


def test_unit_of_work_rolls_back_on_commit_error():
    sync_session = MagicMock()
    sync_session.commit.side_effect = RuntimeError("commit failed")
    with pytest.raises(RuntimeError):
        with UnitOfWork(sync_session):
            pass
    sync_session.rollback.assert_called_once()

    async_session = MagicMock()
    async_session.commit = AsyncMock(side_effect=RuntimeError("async commit failed"))
    async_session.rollback = AsyncMock()

    async def _run_async():
        async with UnitOfWork(async_session):
            pass

    with pytest.raises(RuntimeError):
        asyncio.run(_run_async())
    async_session.rollback.assert_awaited_once()


def test_jwt_handler_tokens_and_invalid_token():
    uid = uuid.uuid4()
    token = create_access_token(uid, AccountType.SYSTEM, None, None)
    payload = decode_token(token)
    assert payload["organisation_id"] is None
    assert payload["employee_id"] is None
    assert payload["token_type"] == "access"

    exp, refresh_tok = create_refresh_token(uid, AccountType.ORGANISATION, uuid.uuid4())
    assert exp > datetime.now() + timedelta(days=6)
    refresh_payload = decode_token(refresh_tok)
    assert refresh_payload["token_type"] == "refresh"

    with pytest.raises(TokenInValid):
        decode_token("not.a.valid.jwt")


def test_user_device_relogin_reactivates_existing_device():
    user_id = uuid.uuid4()
    device_id = uuid.uuid4()
    existing_device = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        device_id=device_id,
        is_login=False,
        logout_time=datetime.now(),
        last_login=None,
    )

    user_device_repo = AsyncMock()
    user_device_repo.get_by_user_and_device_id.return_value = existing_device
    user_device_repo.flush_update.return_value = existing_device
    token_repo = AsyncMock()
    token_repo.get_user_active_token.return_value = None
    created_token_row = SimpleNamespace(id=uuid.uuid4(), refresh_token="tok-123")
    token_repo.create.return_value = created_token_row

    svc = UserDeviceAndTokenService(
        user_device_repo=user_device_repo,
        token_repo=token_repo,
    )
    device_schema = UserDeviceCreate(
        device_type=DeviceType.ANDROID,
        device_unique_id=device_id,
        firebaseFCM_token="fcm-token",
    )
    token_schema = TokenSchema(
        user_id=user_id,
        device_id=device_id,
        refresh_token="tok-123",
        expires_at=datetime.now() + timedelta(days=7),
    )

    device, token_record = asyncio.run(
        svc.create_user_device_and_token(user_id, device_schema, token_schema)
    )
    assert device.is_login is True
    assert device.logout_time is None
    assert token_record is created_token_row
    user_device_repo.create.assert_not_called()
    user_device_repo.flush_update.assert_awaited_once()


def test_model_uuid_defaults_and_nullable_columns():
    assert callable(AttendanceLog.__table__.c.id.default.arg)
    assert callable(OrganisationCalendar.__table__.c.id.default.arg)
    assert callable(EmployeeRoles.__table__.c.id.default.arg)

    leave = LeaveRequest(
        employee_id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        branch_id=uuid.uuid4(),
        start_date=date.today(),
        end_date=date.today(),
        reason="Personal",
        status=LeaveStatus.PENDING,
    )
    assert leave.approved_by is None
    assert leave.approved_at is None

    att = Attendance(
        organisation_id=uuid.uuid4(),
        employee_id=uuid.uuid4(),
        attendance_date=date.today(),
        is_punchin=False,
    )
    assert att.punchin_time is None

    dept = DepartmentModel(organisation_id=uuid.uuid4(), name="HR")
    assert dept.department_head is None


def test_storage_face_matcher_and_date_parser(tmp_path):
    storage = LocalFileService(base_path=str(tmp_path))
    rel = storage.save_attendance_image(
        organisation_id=uuid.uuid4(),
        employee_code="EMP001",
        attendance_id=uuid.uuid4(),
        check_out_type=TypeAttendance.CHECKIN,
        captured_at=datetime(2026, 4, 15, 9, 30),
        image_bytes=b"img",
        extension="jpg",
    )
    assert "TypeAttendance" not in rel
    assert "CHECKIN.jpg" in rel
    assert delete_static_file("/static/uploads/../../secret.txt") is False

    with pytest.raises(FaceNotFound):
        arcface_match(None, [0.1, 0.2])

    with pytest.raises(FaceDoseNotMatch):
        arcface_match([0.0, 0.0], [1.0, 0.0])

    sim, conf = arcface_match([1.0, 0.0], [1.0, 0.0])
    assert sim == 1.0
    assert conf == 100.0

    assert parse_flexible_date(datetime(2026, 3, 15, 14, 30)) == date(2026, 3, 15)


def test_role_shift_and_leave_service_fixes():
    org_id = uuid.uuid4()
    role_id = uuid.uuid4()
    perm_id = uuid.uuid4()

    role_repo = AsyncMock()
    role_repo.get_role.return_value = role_id
    role_repo.get_permission_by_name.return_value = SimpleNamespace(id=perm_id, name="employee.view")
    role_repo.create_role_permissions_bulk.return_value = []
    role_repo.get_role_permission.return_value = ["employee.view"]

    role_svc = OrganisationRolePermissionService(role_repo)
    perms_payload = ListOFPermissions(
        permissions=[
            CreatePermision(
                name="employee.view",
                description="view",
                scope=PermissionScopEnumUpdate.ORGANIZATION,
                assignable=True,
            )
        ]
    )
    assigned = asyncio.run(role_svc.assign_permissions(org_id, "HR", perms_payload))
    assert assigned == ["employee.view"]

    role_repo.get_permission_by_name.return_value = None
    with pytest.raises(PermissionNotFound):
        asyncio.run(role_svc.assign_permissions(org_id, "HR", perms_payload))

    db_mock = MagicMock()
    shift_svc = ShiftService(db_mock)
    shift_svc.shift_repo = AsyncMock()
    shift_svc.shift_repo.branch_belongs_to_organisation.return_value = False
    with pytest.raises(BranchNotFound):
        asyncio.run(
            shift_svc.create_shift(
                ShiftCreate(
                    name="Day",
                    branch_id=uuid.uuid4(),
                    start_time=time(9, 0),
                    end_time=time(17, 0),
                    grace_minutes=10,
                ),
                organisation_id=org_id,
            )
        )

    leave_repo = AsyncMock()
    employee_repo = AsyncMock()
    leave_svc = LeaveService(leave_repo=leave_repo, employee_repo=employee_repo)
    with pytest.raises(AppException) as date_exc:
        asyncio.run(
            leave_svc.apply_leave(
                LeaveCreate(
                    start_date=date(2026, 5, 10),
                    end_date=date(2026, 5, 5),
                    reason="Medical leave request",
                ),
                employee_id=uuid.uuid4(),
                organisation_id=org_id,
                branch_id=uuid.uuid4(),
            )
        )
    assert date_exc.value.status_code == 400


def test_mounted_routes_and_department_list_serialization():
    paths = set(app.openapi()["paths"].keys())
    assert "/department/create-department" in paths
    assert "/department/create-department}" not in paths
    assert "/shifts/" in paths
    assert "/organisation-calendar/{organisation_id}" in paths
    assert "/email_service/test" not in paths

    fake_dept_service = AsyncMock(spec=DepartmentService)
    fake_dept_service.get_all_department.return_value = [
        SimpleNamespace(
            id=1,
            name="Engineering",
            branch_id=uuid.uuid4(),
            department_head=None,
            department_status=DepartmentStatusEnum.ACTIVATE,
        )
    ]

    app.dependency_overrides[get_department_service] = lambda: fake_dept_service
    from app.dependancy.auth_dependency import get_current_auth
    from starlette.requests import Request as StarletteRequest

    def _override_auth(request: StarletteRequest):
        ctx = AuthContext(
            user_id=uuid.uuid4(),
            organisation_id=uuid.uuid4(),
            employee_id=uuid.uuid4(),
            system_role="ORGANISATION",
            permissions={"department"},
        )
        request.state.auth = ctx
        return ctx

    app.dependency_overrides[get_current_auth] = _override_auth
    try:
        client = TestClient(app)
        resp = client.get("/department/get-all-department")
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["departments"][0]["name"] == "Engineering"
    finally:
        app.dependency_overrides.clear()


def test_payroll_worker_salary_and_payslip_fixes():
    salary_structure = SimpleNamespace(
        id=uuid.uuid4(),
        basic_salary=Decimal("30000.00"),
        hra=Decimal("0.00"),
        conveyance=Decimal("0.00"),
    )
    bonus = SimpleNamespace(amount=0.0)
    deduction = SimpleNamespace(amount=1000.0)

    db = MagicMock()
    structure_q = MagicMock()
    structure_q.join.return_value.filter.return_value.first.return_value = salary_structure
    deduction_q = MagicMock()
    deduction_q.filter.return_value.all.return_value = [deduction]
    bonus_q = MagicMock()
    bonus_q.filter.return_value.all.return_value = [bonus]
    db.query.side_effect = [structure_q, deduction_q, bonus_q]

    result = calculate_salary(
        employee_id=uuid.uuid4(),
        branch_id=uuid.uuid4(),
        organisation_id=uuid.uuid4(),
        employee_absences=3,
        employee_present_days=27,
        db=db,
    )
    # 30000 - 1000 deduction - (30000 / 30 * 3 = 3000 LOP) = 26000
    assert result["total_salary"] == 30000.0
    assert result["total_deduction"] == Decimal("4000.00")
    assert result["net_salary"] == 26000.0

    payslip_db = MagicMock()
    payslip_db.query.return_value.filter.return_value.first.return_value = None
    payroll_id = uuid.uuid4()
    slip = create_payslip(
        payroll_id=payroll_id,
        employee_id=uuid.uuid4(),
        total_present_days=27,
        gross_salary=30000.0,
        total_deduction=Decimal("4000.00"),
        net_salary=26000.0,
        total_absent=3,
        db=payslip_db,
    )
    assert slip.payroll_id == payroll_id
    assert slip.total_earnings == 30000.0
    assert slip.total_deductions == Decimal("4000.00")
    payslip_db.commit.assert_not_called()


def test_redis_uuid_serialization_and_email_template(monkeypatch):
    from app.email_service import email_config, service as email_module
    from app.redis_config import redis_config

    fake_redis = AsyncMock()
    fake_redis.xadd.return_value = "1-0"
    monkeypatch.setattr(redis_config, "redis_client", fake_redis)

    org_id = uuid.uuid4()
    asyncio.run(redis_config.publish_payroll_task(org_id, month=4, year=2026))
    fake_redis.xadd.assert_awaited_once_with(
        "payroll_tasks",
        {"organisation_id": str(org_id), "month": 4, "year": 2026},
    )

    assert email_config.TEMPLATE_DIR.exists()
    sent_calls = []

    class FakeFastMail:
        def __init__(self, _conf):
            pass

        async def send_message(self, message, template_name):
            sent_calls.append((message, template_name))

    monkeypatch.setattr(email_module, "FastMail", FakeFastMail)
    asyncio.run(email_module.email_service.send_otp("user@example.com", "654321", name="Ashutosh"))
    asyncio.run(email_module.email_service.send_leave_request_email("user@example.com", name="Ashutosh", approved=False))

    assert sent_calls[0][1] == "otp.html"
    assert sent_calls[0][0].template_body["name"] == "Ashutosh"
    assert sent_calls[1][1] == "leaveReject.html"
