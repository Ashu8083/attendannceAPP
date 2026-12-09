import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.db.UnitOfWork import UnitOfWork
from app.enums.scops import AccountType
from app.enums.user_status_enums import UserStatus
from app.exceptions.custom_exception import (
    EmailAlreadyExists,
    OraganisationNotFound,
    RoleNotFound,
    UserNotFound,
)
from app.exceptions.exception import AppException
from app.models.user_models import User
from app.models.user_role import UserRole
from app.repo.RolePermissionRepo.system_role_permission_repo import SystemRoleRepo
from app.repo.organisation_repo import OrganisationRepo
from app.repo.user_repo import UserRepo
from app.schemas.user import UserCreation, UserStatusUpdate, UserUpdate


class UserService:
    def __init__(
        self,
        userrepo: UserRepo,
        organisation_repo: OrganisationRepo,
        system_role_permission: SystemRoleRepo,
        db: AsyncSession,
    ):
        self.db = db
        self.userrepo = userrepo
        self.organisation_repo = organisation_repo
        self.system_role_permission_repo = system_role_permission

    async def create_user_service(self, user_data: UserCreation):
        existing_user = await self.userrepo.get_by_email(user_email=str(user_data.email))
        if existing_user:
            raise EmailAlreadyExists()

        organisation_id = None
        if user_data.organisation_code:
            organisation_id = await self.organisation_repo.get_organisation_id(
                user_data.organisation_code
            )
            if not organisation_id:
                raise OraganisationNotFound(user_data.organisation_code)

        role = await self.system_role_permission_repo.get_role(role_name=user_data.role_name)
        if not role:
            raise RoleNotFound(user_data.role_name)

        async with UnitOfWork(self.db):
            user_model = User(
                full_name=user_data.full_name,
                organisation_id=organisation_id,
                email=str(user_data.email),
                account_type=user_data.account_type,
                status=UserStatus.ACTIVE,
            )
            user = await self.userrepo.create(user_model)

            user_role_model = UserRole(
                user_id=user.id,
                system_roles_id=role.id,
            )
            await self.system_role_permission_repo.create_system_role(user_role_model)

        logger.info("User created with role: %s", user.id)
        return await self.userrepo.get_by_id(user.id)

    async def get_user(self, user_email: str):
        user = await self.userrepo.get_by_email(user_email)
        if not user:
            logger.info("user not found")
            raise UserNotFound(user_email)
        return user

    async def get_user_by_account_scope(self, account_scope: str):
        return await self.userrepo.get_users_by_account_scope(account_scope)

    async def get_user_status(self, user_email: str, data: UserStatusUpdate):
        user = await self.userrepo.get_by_email(user_email)
        if not user:
            raise UserNotFound(user_email)
        return await self.userrepo.update_status(user, data.status)

    async def update_user(self, user_email: str, data: UserUpdate):
        user = await self.userrepo.get_by_email(user_email)
        if not user:
            raise UserNotFound(user_email)
        return await self.userrepo.update(user, data)

    async def get_user_by_id(self, user_id: uuid.UUID):
        user = await self.userrepo.get_by_id(user_id)
        if not user:
            raise UserNotFound(str(user_id))
        return user

    async def get_user_role_and_permissions(self, user_email: str):
        user = await self.userrepo.get_by_email(user_email)
        if not user:
            raise UserNotFound(user_email)

        roles: list[str] = []
        permissions: list[str] = []
        if user.user_role is not None:
            role_obj = await self.system_role_permission_repo.get_role_by_id(
                user.user_role.system_roles_id
            )
            if role_obj:
                roles.append(role_obj.role_name)
            permissions = await self.system_role_permission_repo.get_role_permissions(
                user.user_role.system_roles_id
            )
        return {
            "email": user.email,
            "account_type": user.account_type.value if user.account_type else None,
            "roles": roles,
            "permissions": permissions,
        }

    async def assign_role_user(self, user_id: uuid.UUID, role_name: str):
        user = await self.userrepo.get_by_id(user_id)
        if not user:
            raise UserNotFound(str(user_id))
        if user.account_type != AccountType.SYSTEM:
            raise AppException(
                message="System roles can only be assigned to SYSTEM users",
                status_code=400,
                error_code="INVALID_ACCOUNT_TYPE",
            )

        role_id = await self.system_role_permission_repo.get_role_id(role_name)
        if not role_id:
            raise RoleNotFound(role_name)

        async with UnitOfWork(self.db):
            if user.user_role:
                user.user_role.system_roles_id = role_id
                role = user.user_role
            else:
                user_role_model = UserRole(
                    user_id=user_id,
                    system_roles_id=role_id,
                )
                role = await self.system_role_permission_repo.create_system_role(user_role_model)

        return {
            "user": user.full_name,
            "role_id": str(role.system_roles_id),
            "role_name": role_name,
        }
