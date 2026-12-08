from typing import List
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging_config import logger
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError
from app.models.employee_role import EmployeeRoles
from app.models.organisation_role import OrganisationRoles
from app.models.organisation_role_permission import OrganisationLevelRolePermissions


class RolePermissionManagerRepo:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def assign_role_to_employee(self, employee_role: EmployeeRoles) -> EmployeeRoles:
        try:
            self.db.add(employee_role)
            await self.db.commit()
            await self.db.refresh(employee_role)
            return employee_role
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionManagerRepo.assign_role_to_employee: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def employee_roles(self, employee_id: UUID) -> List[EmployeeRoles]:
        try:
            stmt = select(EmployeeRoles).where(EmployeeRoles.employee_id == employee_id)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionManagerRepo.employee_roles: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def all_permission_base_on_role(
        self,
        employee_id: UUID,
    ) -> List[OrganisationLevelRolePermissions]:
        try:
            stmt = (
                select(OrganisationLevelRolePermissions)
                .options(selectinload(OrganisationLevelRolePermissions.permission))
                .join(
                    OrganisationRoles,
                    OrganisationLevelRolePermissions.organisation_role_id == OrganisationRoles.id,
                )
                .join(
                    EmployeeRoles,
                    EmployeeRoles.organisation_roles_id == OrganisationRoles.id,
                )
                .where(EmployeeRoles.employee_id == employee_id)
            )
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionManagerRepo.all_permission_base_on_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def unassign_role_employee(self, employee_id: UUID, role_id: UUID) -> None:
        try:
            stmt = delete(EmployeeRoles).where(
                EmployeeRoles.employee_id == employee_id,
                EmployeeRoles.organisation_roles_id == role_id,
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionManagerRepo.unassign_role_employee: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_role_permission(
        self,
        organisation_role_permission: OrganisationLevelRolePermissions,
    ) -> OrganisationLevelRolePermissions:
        try:
            self.db.add(organisation_role_permission)
            await self.db.flush()
            await self.db.refresh(organisation_role_permission)
            return organisation_role_permission
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionManagerRepo.create_role_permission: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def create_role(self, role: OrganisationRoles) -> OrganisationRoles:
        try:
            self.db.add(role)
            await self.db.flush()
            await self.db.refresh(role)
            return role
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionManagerRepo.create_role: %s",
                exc,
            )
            raise DatabaseInternalError() from exc

    async def update_role_permissions(
        self,
        organisation_role_id: UUID,
        permission_ids: List[UUID],
    ) -> List[OrganisationLevelRolePermissions]:
        try:
            del_stmt = delete(OrganisationLevelRolePermissions).where(
                OrganisationLevelRolePermissions.organisation_role_id == organisation_role_id
            )
            await self.db.execute(del_stmt)

            permissions = [
                OrganisationLevelRolePermissions(
                    organisation_role_id=organisation_role_id,
                    permission_id=permission_id,
                )
                for permission_id in permission_ids
            ]
            self.db.add_all(permissions)
            await self.db.commit()
            return permissions
        except AppException:
            raise
        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Internal repository error in RolePermissionManagerRepo.update_role_permissions: %s",
                exc,
            )
            raise DatabaseInternalError() from exc
