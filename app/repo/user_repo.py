from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging_config import logger
from app.enums.scops import AccountType
from app.enums.user_status_enums import UserStatus
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.employee_models import Employee
from app.models.employee_role import EmployeeRoles
from app.models.organisation_role import OrganisationRoles
from app.models.organisation_role_permission import OrganisationLevelRolePermissions
from app.models.system_role_permission import SystemRolePermissions
from app.models.system_roles import SystemRoles
from app.models.user_models import User
from app.models.user_role import UserRole
from app.schemas.user import UserStatusUpdate, UserUpdate


class UserRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _auth_options(self):
        return (
            selectinload(User.organisation),
            selectinload(User.employee)
            .selectinload(Employee.employee_roles)
            .selectinload(EmployeeRoles.role)
            .selectinload(OrganisationRoles.organisation_role_permissions)
            .selectinload(OrganisationLevelRolePermissions.permission),
            selectinload(User.user_role)
            .selectinload(UserRole.system_roles)
            .selectinload(SystemRoles.system_role_permissions)
            .selectinload(SystemRolePermissions.permission),
        )

    async def create(self, user: User) -> User:
        try:
            self.db.add(user)
            await self.db.flush()
            await self.db.refresh(user)
            return user
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.create: %s", exc)
            raise DatabaseInternalError() from exc

    async def update(self, user: User, update_data: UserUpdate | UserStatusUpdate) -> User:
        try:
            for field, value in update_data.model_dump(exclude_unset=True).items():
                setattr(user, field, value)
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            return user
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.update: %s", exc)
            raise DatabaseInternalError() from exc

    async def update_status(self, user: User, status: UserStatus) -> User:
        try:
            user.status = status
            self.db.add(user)
            await self.db.commit()
            await self.db.refresh(user)
            return user
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.update_status: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_email(self, user_email: str) -> User | None:
        try:
            stmt = (
                select(User)
                .options(*self._auth_options())
                .where(User.email == user_email)
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.get_by_email: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_by_id(self, user_id: UUID) -> User | None:
        try:
            stmt = (
                select(User)
                .options(*self._auth_options())
                .where(User.id == user_id)
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.get_by_id: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_active_user_with_employee(self, user_id: UUID) -> User | None:
        try:
            stmt = (
                select(User)
                .options(*self._auth_options())
                .where(User.id == user_id, User.status == UserStatus.ACTIVE)
            )
            result = await self.db.execute(stmt)
            return result.scalars().first()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.get_active_user_with_employee: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_id_by_email(self, email: str) -> UUID | None:
        try:
            stmt = select(User.id).where(User.email == email)
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.get_id_by_email: %s", exc)
            raise DatabaseInternalError() from exc

    async def get_users_by_account_scope(
        self,
        account_scope: AccountType | str,
    ) -> List[User]:
        try:
            try:
                resolved_scope = (
                    account_scope
                    if isinstance(account_scope, AccountType)
                    else AccountType(account_scope)
                )
            except ValueError as exc:
                raise AppException(
                    message=f"Invalid account scope '{account_scope}'",
                    status_code=400,
                    error_code="INVALID_ACCOUNT_SCOPE",
                ) from exc

            stmt = (
                select(User)
                .options(selectinload(User.organisation))
                .where(User.account_type == resolved_scope)
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception("Internal repository error in UserRepo.get_users_by_account_scope: %s", exc)
            raise DatabaseInternalError() from exc
