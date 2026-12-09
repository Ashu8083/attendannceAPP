from typing import Any, List

from app.enums.scops import AccountType
from app.exceptions.custom_exception import (
    PermissionNotFound,
    RoleAlreadyExist,
    RoleNotFound,
    UserNotFound,
)
from app.exceptions.exception import AppException
from app.models.system_role_permission import SystemRolePermissions
from app.models.system_roles import SystemRoles
from app.models.user_role import UserRole
from app.repo.RolePermissionRepo.system_role_permission_repo import SystemRoleRepo
from app.repo.user_repo import UserRepo
from app.schemas.role_schema import CreateRoleSchema, ListOFPermissions


class SystemRoleService:
    def __init__(self, repo: SystemRoleRepo, user_repo: UserRepo):
        self.repo = repo
        self.user_repo = user_repo

    async def create_role(self, data: CreateRoleSchema) -> SystemRoles:
        existing_role = await self.repo.get_role(data.name)
        if existing_role:
            raise RoleAlreadyExist()

        role_model = SystemRoles(
            role_name=data.name,
            description=data.description,
        )
        return await self.repo.create_role(role_model)

    async def get_role_details(self, role_name: str) -> SystemRoles:
        role = await self.repo.get_role(role_name)
        if not role:
            raise RoleNotFound(role_name=role_name)
        return role

    async def get_all_roles(self) -> List[SystemRoles]:
        return await self.repo.get_all_roles()

    async def delete_role(self, role_name: str) -> bool:
        role = await self.repo.get_role(role_name)
        if not role:
            raise RoleNotFound(role_name=role_name)
        await self.repo.delete_role(role)
        return True

    async def create_role_permissions(
        self,
        role_name: str,
        permissions: ListOFPermissions,
    ) -> SystemRoles:
        role = await self.repo.get_role(role_name)
        if not role:
            raise RoleNotFound(role_name=role_name)

        role_permissions = []
        for permission_data in permissions.permissions:
            permission = await self.repo.get_permission(
                permission_data.name,
                system_only=True,
            )
            if not permission:
                raise PermissionNotFound(permission_data.name)

            role_permissions.append(
                SystemRolePermissions(
                    system_roles_id=role.id,
                    permission_id=permission.id,
                )
            )

        await self.repo.create_role_permissions_system(role_permissions)
        return role

    async def get_role_permissions(self, role_name: str) -> List[str]:
        role = await self.repo.get_role(role_name)
        if not role:
            raise RoleNotFound(role_name=role_name)
        return await self.repo.get_role_permissions(role.id)

    async def get_all_system_permissions(self) -> List[Any]:
        return await self.repo.get_all_system_permissions()

    async def assign_sytem_role_permission(
        self,
        user_email: str,
        user_role: str,
        permission_list: ListOFPermissions | None = None,
    ):
        role = await self.repo.get_role(user_role)
        if not role:
            raise RoleNotFound(role_name=user_role)
        user = await self.user_repo.get_by_email(user_email)
        if not user:
            raise UserNotFound(user_email)
        if user.account_type == AccountType.ORGANISATION:
            raise AppException(
                message="User has no access to System",
                status_code=403,
                error_code="FORBIDDEN",
            )

        if permission_list and permission_list.permissions:
            await self.create_role_permissions(
                role_name=user_role,
                permissions=permission_list,
            )

        user_role_mapping = await self.repo.assign_user_role(
            UserRole(
                user_id=user.id,
                system_roles_id=role.id,
            )
        )
        return user_role_mapping
