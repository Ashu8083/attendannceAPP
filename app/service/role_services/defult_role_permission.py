from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.enums.permission_scop import PermissionScopEnumUpdate
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.organisation_role import OrganisationRoles
from app.models.organisation_role_permission import OrganisationLevelRolePermissions
from app.models.permission_model import Permission


class DefaultRolePermissionService:
    DEFAULT_ROLES = [
        {"name": "Admin", "description": "Full access to the organization"},
        {"name": "HR", "description": "Manage employees and leave"},
        {"name": "Manager", "description": "Manage team attendance and leave"},
        {"name": "Employee", "description": "Basic employee access"},
    ]

    DEFAULT_ROLE_PERMISSIONS = {
        "Admin": ["*"],
        "HR": [
            "employee.create",
            "employee.view",
            "employee.update",
            "department",
            "department.create",
            "department.view",
            "department.update",
            "leave.view",
            "leave.approve",
            "leave.reject",
            "shift.manage",
            "branch.manage",
            "attendance.view",
            "attendance.update",
        ],
        "Manager": [
            "employee.view",
            "leave.view",
            "leave.approve",
            "leave.reject",
            "attendance.view",
        ],
        "Employee": [
            "attendance.punch",
            "leave.self.request",
            "leave.request.view",
        ],
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_default_roles(self, organisation_id):
        """Creates default organisation roles and assigns organisation-scoped permissions."""
        created_roles = []
        try:
            for role_data in self.DEFAULT_ROLES:
                role = OrganisationRoles(
                    role_name=role_data["name"],
                    description=role_data["description"],
                    organisation_id=organisation_id,
                )
                self.db.add(role)
                created_roles.append(role)

            await self.db.flush()

            mappings = []
            for role in created_roles:
                permission_names = self.DEFAULT_ROLE_PERMISSIONS.get(role.role_name, [])
                if "*" in permission_names:
                    res = await self.db.execute(
                        select(Permission).where(
                            Permission.scope == PermissionScopEnumUpdate.ORGANIZATION
                        )
                    )
                else:
                    res = await self.db.execute(
                        select(Permission).where(
                            Permission.scope == PermissionScopEnumUpdate.ORGANIZATION,
                            Permission.name.in_(permission_names),
                        )
                    )
                permissions = res.scalars().all()

                for permission in permissions:
                    mappings.append(
                        OrganisationLevelRolePermissions(
                            organisation_role_id=role.id,
                            permission_id=permission.id,
                        )
                    )

            self.db.add_all(mappings)
            await self.db.commit()

            for role in created_roles:
                await self.db.refresh(role)

            return created_roles
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal error in DefaultRolePermissionService.create_default_roles: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
