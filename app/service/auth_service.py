from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.auth_cntx import AuthContext
from app.core.logging_config import logger
from app.core.otpgenerate import generate_otp_for_user
from app.db.UnitOfWork import UnitOfWork
from app.email_service.service import email_service
from app.enums.scops import AccountType
from app.enums.token_schema import TokenSchema
from app.enums.user_status_enums import UserStatus
from app.exceptions.custom_exception import (
    OtpInValid,
    PermissionDenied,
    TokenInValid,
    UserNotFound,
)
from app.models.temp_otp_storage import TempOtpStorage
from app.models.token import Token
from app.repo.AuthRepo import AuthRepo
from app.repo.RolePermissionRepo.organisation_role_permission import (
    OrganisationLevelRolePermissionsRepo,
)
from app.repo.RolePermissionRepo.system_role_permission_repo import SystemRoleRepo
from app.repo.token_repo import TokenRepo
from app.repo.user_device_repo import UserDeviceDetailRepo
from app.repo.user_repo import UserRepo
from app.schemas.auth_schema import AuthResponse, RefreshAccessToken
from app.schemas.otp_schema import OTPSchema
from app.schemas.user_device_schema import CreateUserDeviceSchema
from app.schemas.userdevice_schema import UserDeviceCreate
from app.security.jwt_handler import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.service.user_device_service import UserDeviceAndTokenService


class AuthService:
    def __init__(
        self,
        db: AsyncSession,
        auth_repo: AuthRepo,
        user_repo: UserRepo,
        system_role_repo: SystemRoleRepo,
        token_repo: TokenRepo,
        user_device_repo: UserDeviceDetailRepo,
        user_device_and_token_service: UserDeviceAndTokenService,
        org_role_repo: OrganisationLevelRolePermissionsRepo,
    ):
        self.db = db
        self.auth_repo = auth_repo
        self.user_repo = user_repo
        self.token_repo = token_repo
        self.org_role_repo = org_role_repo
        self.sys_role_repo = system_role_repo
        self.user_device_repo = user_device_repo
        self.user_device_and_token_service = user_device_and_token_service

    @staticmethod
    def _ensure_user_active(user) -> None:
        user_status = getattr(user, "status", None)
        if isinstance(user_status, UserStatus) and user_status != UserStatus.ACTIVE:
            raise PermissionDenied()

    @staticmethod
    def _normalize_device_schema(
        user_device: UserDeviceCreate | CreateUserDeviceSchema,
    ) -> UserDeviceCreate:
        if isinstance(user_device, CreateUserDeviceSchema):
            return UserDeviceCreate(
                device_type=user_device.device_type,
                device_unique_id=user_device.user_device_unique_id,
                firebaseFCM_token=user_device.firebaseFCMToken,
            )
        return user_device

    def _collect_permissions(self, user) -> tuple[set[str], UUID | None]:
        permissions: set[str] = set()
        employee_id = None

        if user.account_type == AccountType.ORGANISATION:
            employee = user.employee
            if employee:
                employee_id = employee.id
                for employee_role in employee.employee_roles:
                    role = employee_role.role
                    if not role:
                        continue
                    for role_permission in role.organisation_role_permissions:
                        if role_permission.permission:
                            permissions.add(role_permission.permission.name)

        elif user.account_type == AccountType.SYSTEM:
            if user.user_role and user.user_role.system_roles:
                role = user.user_role.system_roles
                for rp in role.system_role_permissions:
                    if rp.permission:
                        permissions.add(rp.permission.name)

        return permissions, employee_id

    async def verify_otp(
        self,
        otp_schema: OTPSchema,
        user_device: UserDeviceCreate | CreateUserDeviceSchema,
    ):
        logger.info(f"verify otp for user {otp_schema.user_email}")
        user = await self.user_repo.get_by_email(str(otp_schema.user_email))
        if not user:
            logger.info(f"user with email {otp_schema.user_email} not found")
            raise UserNotFound(f"User with email {otp_schema.user_email} not found")
        self._ensure_user_active(user)

        otp = await self.auth_repo.get_active_otp(user.id)
        if not otp or otp.otp != otp_schema.otp:
            raise OtpInValid()

        permissions, employee_id = self._collect_permissions(user)

        access_token = create_access_token(
            user.id,
            user_role=user.account_type,
            organisation_id=user.organisation_id,
            employee_id=employee_id,
            permissions=permissions,
        )
        refresh_expires_at, refresh_token = create_refresh_token(
            user.id,
            user_role=user.account_type,
            organisation_id=user.organisation_id,
        )

        user_device_schema = self._normalize_device_schema(user_device)
        token_schema = TokenSchema(
            user_id=user.id,
            device_id=None,
            refresh_token=refresh_token,
            expires_at=refresh_expires_at,
        )

        async with UnitOfWork(self.db):
            otp.is_expired = True
            await self.auth_repo.update_otp(otp)
            await self.user_device_and_token_service.create_user_device_and_token(
                user.id,
                user_device_schema,
                token_schema,
            )

        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="Bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            permission_list=list(permissions),
        )

    async def logout(
        self,
        user_email: str,
        device_unique: str,
        authenticated_user_id: UUID | None = None,
    ):
        user = await self.user_repo.get_by_email(user_email)
        if not user:
            raise UserNotFound(f"User with email {user_email} not found")

        if authenticated_user_id is not None and user.id != authenticated_user_id:
            raise PermissionDenied()

        try:
            device_uuid = UUID(str(device_unique))
        except ValueError as exc:
            raise TokenInValid() from exc

        async with UnitOfWork(self.db):
            _, user_device = await self.user_device_and_token_service.make_logout_and_revoke_refresh_token(
                user.id,
                device_uuid,
            )
        logger.info("user got logged out from the system user_id :%s", user.id)
        return user_device

    async def generate_otp_service(self, user_email: str, background_task: BackgroundTasks):
        user = await self.user_repo.get_by_email(user_email)
        if not user:
            raise UserNotFound(f"User with email {user_email} not found")
        self._ensure_user_active(user)

        otp_code = generate_otp_for_user()
        expires_at = datetime.now() + timedelta(minutes=5)
        expire_time = expires_at.time()
        temp_otp = await self.auth_repo.get_otp_by_user_id(user.id)

        if temp_otp:
            temp_otp.otp = otp_code
            temp_otp.date = expires_at
            temp_otp.is_expired = False
            temp_otp.expire_time = expire_time
            otp_model = await self.auth_repo.commit_otp(temp_otp)
        else:
            new_otp = TempOtpStorage(
                otp=otp_code,
                date=expires_at,
                expire_time=expire_time,
                user_id=user.id,
                is_expired=False,
            )
            otp_model = await self.auth_repo.create_otp(new_otp)

        background_task.add_task(
            email_service.send_otp,
            email=user_email,
            otp=otp_model.otp,
            name=user.full_name,
        )
        return otp_model

    async def refresh_access_token(self, authSchema: RefreshAccessToken):
        payload = decode_token(authSchema.refresh_token)
        if payload.get("token_type") != "refresh":
            raise TokenInValid()

        user = await self.user_repo.get_by_email(str(authSchema.user_email))
        if not user:
            raise UserNotFound(f"User with email {authSchema.user_email} not found")
        self._ensure_user_active(user)

        if str(user.id) != str(payload.get("user_id")):
            raise TokenInValid()

        try:
            device_uuid = UUID(str(authSchema.device_unique_id))
        except ValueError as exc:
            raise TokenInValid() from exc

        device = await self.user_device_repo.get_user_active_device(
            user.id,
            device_uuid,
        )
        if not device:
            raise TokenInValid()

        db_store_refresh_token = await self.token_repo.get_user_active_token(
            user.id,
            device_id=device.id,
        )
        if not db_store_refresh_token or db_store_refresh_token.refresh_token != authSchema.refresh_token:
            raise TokenInValid()

        now_utc_naive = datetime.now(timezone.utc).replace(tzinfo=None)
        if db_store_refresh_token.expires_at <= now_utc_naive:
            raise TokenInValid()

        permissions, employee_id = self._collect_permissions(user)

        access_token = create_access_token(
            user.id,
            user_role=user.account_type,
            organisation_id=user.organisation_id,
            employee_id=employee_id,
            permissions=permissions,
        )
        refresh_expires_at, new_refresh_token = create_refresh_token(
            user.id,
            user_role=user.account_type,
            organisation_id=user.organisation_id,
        )

        token_model = Token(
            user_id=user.id,
            device_id=device.id,
            refresh_token=new_refresh_token,
            expires_at=refresh_expires_at,
        )

        async with UnitOfWork(self.db):
            db_store_refresh_token.is_revoked = True
            await self.token_repo.create(token_model)

        return AuthResponse(
            access_token=access_token,
            refresh_token=new_refresh_token,
            token_type="Bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            permission_list=list(permissions),
        )

    @staticmethod
    def build_auth_context_from_payload(payload: dict) -> AuthContext | None:
        """Build AuthContext directly from JWT claims when embedded permissions are present."""
        if payload.get("token_type") != "access":
            raise TokenInValid()

        raw_permissions = payload.get("permissions")
        raw_system_role = payload.get("system_role")
        raw_user_id = payload.get("user_id")
        if raw_permissions is None or raw_system_role is None or raw_user_id is None:
            return None

        if not isinstance(raw_permissions, (list, tuple, set)):
            raise TokenInValid()

        try:
            user_id = UUID(str(raw_user_id))
            raw_org_id = payload.get("organisation_id")
            raw_emp_id = payload.get("employee_id")
            organisation_id = UUID(str(raw_org_id)) if raw_org_id is not None else None
            employee_id = UUID(str(raw_emp_id)) if raw_emp_id is not None else None
        except (ValueError, TypeError) as exc:
            raise TokenInValid() from exc

        return AuthContext(
            user_id=user_id,
            organisation_id=organisation_id,
            system_role=str(raw_system_role),
            employee_id=employee_id,
            permissions={str(perm) for perm in raw_permissions},
        )

    async def verify_access_token(self, token: str) -> AuthContext:
        payload = decode_token(token)
        fast_auth = self.build_auth_context_from_payload(payload)
        if fast_auth is not None:
            return fast_auth

        user = await self.user_repo.get_by_id(payload.get("user_id"))
        if not user:
            raise UserNotFound()
        self._ensure_user_active(user)

        permissions, employee_id = self._collect_permissions(user)

        return AuthContext(
            user_id=user.id,
            organisation_id=user.organisation_id,
            system_role=user.account_type.value,
            employee_id=employee_id,
            permissions=permissions,
        )
