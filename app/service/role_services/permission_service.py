from app.exceptions.custom_exception import PermissionAlreadyExist
from app.models.permission_model import Permission
from app.repo.RolePermissionRepo.role_repo import RolePermissionRepo
from app.schemas.role_schema import CreateListOfPermissions, CreatePermision


class RoleService:
    def __init__(self, role_repo: RolePermissionRepo) -> None:
        self.role_repo = role_repo

    async def create_permission(self, create_permission_schema: CreatePermision) -> Permission:
        existing = await self.role_repo.get_permission_by_name(create_permission_schema.name)
        if existing:
            raise PermissionAlreadyExist()

        permission_model = Permission(
            name=create_permission_schema.name,
            description=create_permission_schema.description,
            scope=create_permission_schema.scope,
            assignable=create_permission_schema.assignable,
        )
        return await self.role_repo.create_permission(permission_model)

    async def create_list_permission(self, schema: CreateListOfPermissions):
        names = [p.name for p in schema.permissions]
        existing = await self.role_repo.get_permissions_by_names(names)
        existing_names = {p.name for p in existing}

        permission_models = [
            Permission(
                name=permission.name,
                description=permission.description,
                scope=permission.scope,
                assignable=permission.assignable,
            )
            for permission in schema.permissions
            if permission.name not in existing_names
        ]

        if permission_models:
            return await self.role_repo.create_permissions(permission_models)
        return []
