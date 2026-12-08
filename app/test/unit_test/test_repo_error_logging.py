import asyncio
import logging
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request

from app.core.request_context import request_id_ctx
from app.exceptions.exception import AppException
from app.exceptions.exception_handaler import app_exception_handler
from app.exceptions.sql_exception import DatabaseInternalError
from app.repo.RolePermissionRepo.organisation_role_permission import (
    OrganisationLevelRolePermissionsRepo,
)
from app.repo.RolePermissionRepo.system_role_permission_repo import SystemRoleRepo
from app.repo.branch_repo import BranchRepo
from app.repo.department_repo import DepartmentRepo
from app.repo.employee_repo import EmployeeRepo
from app.repo.organisation_calender_repo import OrganisationCalendarRepo
from app.repo.organisation_repo import OrganisationRepo
from app.repo.payroll_repo import PayrollRepo


def test_repo_logs_internal_error_and_hides_details_from_user(caplog):
    mock_db = AsyncMock()
    mock_db.execute.side_effect = SQLAlchemyError(
        'duplicate key value violates unique constraint "uq_org_employee_code"'
    )
    repo = EmployeeRepo(mock_db)

    token = request_id_ctx.set("req-test-123")
    try:
        with caplog.at_level(logging.ERROR, logger="attendance"):
            with pytest.raises(DatabaseInternalError) as exc_info:
                asyncio.run(repo.get_employee_by_id(uuid.uuid4()))
    finally:
        request_id_ctx.reset(token)

    mock_db.rollback.assert_awaited_once()
    assert exc_info.value.status_code == 500
    assert exc_info.value.error_code == "INTERNAL_SERVER_ERROR"
    assert exc_info.value.message == "Something went wrong."

    # Verify full internal error was logged at ERROR level
    error_messages = [rec.getMessage() for rec in caplog.records if rec.levelno >= logging.ERROR]
    assert any(
        "EmployeeRepo.get_employee_by_id" in msg and "uq_org_employee_code" in msg
        for msg in error_messages
    )

    # Verify HTTP response returned to user omits internal SQL/constraint details
    dummy_request = Request({"type": "http", "method": "GET", "path": "/employees/get-employee", "headers": []})
    response = asyncio.run(app_exception_handler(dummy_request, exc_info.value))
    body = response.body.decode("utf-8")
    assert response.status_code == 500
    assert "Something went wrong." in body
    assert "uq_org_employee_code" not in body
    assert "duplicate key" not in body


@pytest.mark.parametrize(
    ("repo_cls", "method_name", "args", "expected_log_label"),
    [
        (BranchRepo, "get_branch_by_id", (uuid.uuid4(),), "BranchRepo.get_branch_by_id"),
        (DepartmentRepo, "get_by_id", (1,), "DepartmentRepo.get_by_id"),
        (OrganisationRepo, "get_by_id", (uuid.uuid4(),), "OrganisationRepo.get_by_id"),
        (PayrollRepo, "get_payroll_row", (uuid.uuid4(),), "PayrollRepo.get_payroll_row"),
        (
            OrganisationCalendarRepo,
            "get_organisation_calendar_by_id",
            (uuid.uuid4(),),
            "OrganisationCalendarRepo.get_organisation_calendar_by_id",
        ),
        (
            OrganisationLevelRolePermissionsRepo,
            "get_all_role",
            (uuid.uuid4(),),
            "OrganisationLevelRolePermissionsRepo.get_all_role",
        ),
        (SystemRoleRepo, "get_all_roles", (), "SystemRoleRepo.get_all_roles"),
    ],
)
def test_independent_repo_error_handling_and_rollback(
    caplog,
    repo_cls,
    method_name,
    args,
    expected_log_label,
):
    assert repo_cls.__bases__ == (object,)

    mock_db = AsyncMock()
    mock_db.execute.side_effect = RuntimeError("sensitive internal db failure")
    repo = repo_cls(mock_db)

    with caplog.at_level(logging.ERROR, logger="attendance"):
        with pytest.raises(DatabaseInternalError) as exc_info:
            asyncio.run(getattr(repo, method_name)(*args))

    mock_db.rollback.assert_awaited_once()
    assert exc_info.value.status_code == 500
    assert exc_info.value.message == "Something went wrong."
    assert any(
        expected_log_label in rec.getMessage() and "sensitive internal db failure" in rec.getMessage()
        for rec in caplog.records
        if rec.levelno >= logging.ERROR
    )


def test_repo_re_raises_app_exception_without_wrapping():
    mock_db = AsyncMock()
    mock_db.execute.side_effect = AppException("Domain error", status_code=404, error_code="NOT_FOUND")
    repo = DepartmentRepo(mock_db)

    with pytest.raises(AppException) as exc_info:
        asyncio.run(repo.get_by_id(1))

    mock_db.rollback.assert_not_awaited()
    assert exc_info.value.status_code == 404
    assert exc_info.value.error_code == "NOT_FOUND"
    assert exc_info.value.message == "Domain error"
