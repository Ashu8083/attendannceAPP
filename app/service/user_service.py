import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.db.UnitOfWork import UnitOfWork
from app.enums.user_status_enums import UserStatus
from app.exceptions.custom_exception import EmailAlreadyExists, UserNotFound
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

        organisation_id = (
            await self.organisation_repo.get_organisation_id(user_data.organisation_code)
            if user_data.organisation_code
            else None
        )
        role = await self.system_role_permission_repo.get_role(role_name=user_data.role_name)
        if not role:
            raise ValueError(f"System role '{user_data.role_name}' not found")

        try:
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
        except AppException:
            raise
        except Exception as e:
            logger.error(f"error while creating user {e}")
            raise ValueError("error while creating UserCreation")

        logger.info("< ------- user created with role --------- >")
        return user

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
            raise ValueError("user not found")
        return await self.userrepo.update_status(user, data.status)

    async def update_user(self, user_email: str, data: UserUpdate):
        user = await self.userrepo.get_by_email(user_email)
        if not user:
            raise ValueError("user not found")
        return await self.userrepo.update(user, data)

    async def get_user_by_id(self, user_id: uuid.UUID):
        return await self.userrepo.get_by_id(user_id)

    async def assign_role_user(self, user_id: uuid.UUID, role_name: str):
        user = await self.userrepo.get_by_id(user_id)
        if not user:
            raise ValueError("user not found")
        role_id = await self.system_role_permission_repo.get_role_id(role_name)
        if not role_id:
            raise ValueError(f"Role '{role_name}' not found")

        logger.info(f"assigning role {role_id}")
        user_role_model = UserRole(
            user_id=user_id,
            system_roles_id=role_id,
        )
        role = await self.system_role_permission_repo.create_system_role(user_role_model)
        await self.db.commit()

        return {
            "user": user.full_name,
            "role": role,
        }
