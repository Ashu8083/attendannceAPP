import asyncio
from types import SimpleNamespace
from unittest.mock import patch
import uuid

import pytest

from app.auth.auth_cntx import AuthContext
from app.enums.scops import AccountType
from app.enums.user_status_enums import UserStatus
from app.exceptions.custom_exception import TokenInValid, UserNotFound


class TestAuthService:

    @patch("app.service.auth_service.decode_token")
    def test_verify_token_access_token(
        self,
        decode_token_mock,
        user_repo,
        user,
        user_id,
        auth_service,
        organisation_id,
        employee_id,
    ):
        decode_token_mock.return_value = {
            "user_id": str(user_id),
            "organisation_id": str(organisation_id),
            "employee_id": str(employee_id),
            "token_type": "access",
        }
        user_repo.get_by_id.return_value = user
        result = asyncio.run(auth_service.verify_access_token("user_token"))
        assert isinstance(result, AuthContext)

    @patch("app.service.auth_service.decode_token")
    def test_verify_token_rejects_refresh_token_as_access(
        self,
        decode_token_mock,
        auth_service,
        user_id,
    ):
        decode_token_mock.return_value = {
            "user_id": str(user_id),
            "token_type": "refresh",
        }
        with pytest.raises(TokenInValid):
            asyncio.run(auth_service.verify_access_token("refresh_token"))

    @patch("app.service.auth_service.decode_token")
    def test_verify_token_system_user_succeeds(
        self,
        decode_token_mock,
        user_repo,
        system_role_repo,
        auth_service,
        user_id,
    ):
        role_id = uuid.uuid4()
        decode_token_mock.return_value = {
            "user_id": str(user_id),
            "token_type": "access",
        }
        system_user = SimpleNamespace(
            id=user_id,
            organisation_id=None,
            account_type=AccountType.SYSTEM,
            status=UserStatus.ACTIVE,
            employee=None,
            user_role=SimpleNamespace(
                system_roles_id=role_id,
                system_roles=SimpleNamespace(
                    system_role_permissions=[
                        SimpleNamespace(permission=SimpleNamespace(name="organisation.create"))
                    ]
                ),
            ),
        )
        user_repo.get_by_id.return_value = system_user

        result = asyncio.run(auth_service.verify_access_token("system_token"))
        assert isinstance(result, AuthContext)
        assert result.organisation_id is None
        assert result.employee_id is None
        assert result.system_role == "SYSTEM"
        assert "organisation.create" in result.permissions
        assert result.user_id == user.id

    @patch("app.service.auth_service.decode_token")
    def test_user_not_found(
        self,
        decode_token_mock,
        user_repo,
        user,
        user_id,
        auth_service,
        organisation_id,
        employee_id,
    ):
        decode_token_mock.return_value = {
            "user_id": None,
            "organisation_id": str(organisation_id),
            "employee_id": str(employee_id),
            "token_type": "access",
        }
        user_repo.get_by_id.return_value = None

        with pytest.raises(UserNotFound):
            asyncio.run(auth_service.verify_access_token("user_token"))

    @patch("app.service.auth_service.decode_token")
    def test_employee_inactive(
        self,
        decode_token_mock,
        user_repo,
        user,
        user_id,
        auth_service,
        organisation_id,
        employee_id,
    ):
        decode_token_mock.return_value = {
            "user_id": str(user_id),
            "token_type": "access",
        }
        user_repo.get_by_id.return_value = user
        result = asyncio.run(auth_service.verify_access_token("user_token"))
        assert isinstance(result, AuthContext)

    @patch("app.service.auth_service.decode_token")
    def test_verify_token_rejects_refresh_token_as_access(
        self,
        decode_token_mock,
        auth_service,
        user_id,
    ):
        decode_token_mock.return_value = {
            "user_id": str(user_id),
            "token_type": "refresh",
        }
        with pytest.raises(TokenInValid):
            asyncio.run(auth_service.verify_access_token("refresh_token"))

    @patch("app.service.auth_service.decode_token")
    def test_verify_token_system_user_succeeds(
        self,
        decode_token_mock,
        user_repo,
        system_role_repo,
        auth_service,
        user_id,
    ):
        role_id = uuid.uuid4()
        decode_token_mock.return_value = {
            "user_id": str(user_id),
            "token_type": "access",
        }
        system_user = SimpleNamespace(
            id=user_id,
            organisation_id=None,
            account_type=AccountType.SYSTEM,
            status=UserStatus.ACTIVE,
            employee=None,
            user_role=SimpleNamespace(
                system_roles_id=role_id,
                system_roles=SimpleNamespace(
                    system_role_permissions=[
                        SimpleNamespace(permission=SimpleNamespace(name="organisation.create"))
                    ]
                ),
            ),
        )
        user_repo.get_by_id.return_value = system_user

        result = asyncio.run(auth_service.verify_access_token("system_token"))
        assert isinstance(result, AuthContext)
        assert result.organisation_id is None
        assert result.employee_id is None
        assert result.system_role == "SYSTEM"
        assert "organisation.create" in result.permissions
