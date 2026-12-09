from fastapi import Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.database import AsyncSessionLocal
from app.exceptions.custom_exception import TokenInValid
from app.repo.AuthRepo import AuthRepo
from app.repo.RolePermissionRepo.organisation_role_permission import (
    OrganisationLevelRolePermissionsRepo,
)
from app.repo.RolePermissionRepo.system_role_permission_repo import SystemRoleRepo
from app.repo.token_repo import TokenRepo
from app.repo.user_device_repo import UserDeviceDetailRepo
from app.repo.user_repo import UserRepo
from app.security.jwt_handler import decode_token
from app.service.auth_service import AuthService
from app.service.user_device_service import UserDeviceAndTokenService

bearer_scheme = HTTPBearer()


async def get_current_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
):
    token = credentials.credentials
    payload = decode_token(token)
    auth = AuthService.build_auth_context_from_payload(payload)
    if auth is not None:
        request.state.auth = auth
        return auth

    async with AsyncSessionLocal() as db_session:
        auth_service = AuthService(
            db=db_session,
            auth_repo=AuthRepo(db_session),
            user_repo=UserRepo(db_session),
            system_role_repo=SystemRoleRepo(db_session),
            token_repo=TokenRepo(db_session),
            user_device_repo=UserDeviceDetailRepo(db_session),
            user_device_and_token_service=UserDeviceAndTokenService(
                user_device_repo=UserDeviceDetailRepo(db_session),
                token_repo=TokenRepo(db_session),
            ),
            org_role_repo=OrganisationLevelRolePermissionsRepo(db_session),
        )
        auth = await auth_service.verify_access_token(token)
        if auth is None:
            raise TokenInValid()
        request.state.auth = auth
        return auth
