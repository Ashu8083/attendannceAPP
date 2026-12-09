from uuid import UUID

from fastapi import APIRouter, Depends

from app.auth.permission_check import PermissionChecker
from app.dependancy.service_dependancy import get_user_service
from app.schemas.user import (
    UserCreation,
    UserDetailsRespone,
    UserStatusUpdate,
    UserUpdate,
)
from app.service.user_service import UserService

user_router = APIRouter(prefix="/user", tags=["user"])


@user_router.post(
    "/create-user",
    response_model=UserDetailsRespone,
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def create_user(
    user_data: UserCreation,
    service: UserService = Depends(get_user_service),
):
    return await service.create_user_service(user_data)


@user_router.put(
    "/update-user/{user_email}",
    response_model=UserDetailsRespone,
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def update_user(
    user_email: str,
    user_data: UserUpdate,
    service: UserService = Depends(get_user_service),
):
    return await service.update_user(user_email, user_data)


@user_router.get(
    "/get-user/{user_email}",
    response_model=UserDetailsRespone,
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def get_user(
    user_email: str,
    service: UserService = Depends(get_user_service),
):
    return await service.get_user(user_email)


@user_router.get(
    "/user-status",
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def get_user_status(
    user_email: str,
    service: UserService = Depends(get_user_service),
):
    user = await service.get_user(user_email)
    return {"email": user.email, "status": user.status}


@user_router.patch(
    "/user-status/{user_email}",
    response_model=UserDetailsRespone,
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def update_user_status(
    user_email: str,
    status_data: UserStatusUpdate,
    service: UserService = Depends(get_user_service),
):
    return await service.get_user_status(user_email, status_data)


@user_router.post(
    "/get_user_role_permissions",
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def get_user_role_permissions(
    useremail: str,
    service: UserService = Depends(get_user_service),
):
    return await service.get_user_role_and_permissions(useremail)


@user_router.get(
    "/get-user-by-account-scope",
    response_model=list[UserDetailsRespone],
    dependencies=[Depends(PermissionChecker("admin.manager", "SYSTEM"))],
)
async def get_user_account_scope(
    account_scope: str,
    service: UserService = Depends(get_user_service),
):
    return await service.get_user_by_account_scope(account_scope)


@user_router.post(
    "/assign-user-role",
    dependencies=[Depends(PermissionChecker("system_role.permission.assign", "SYSTEM"))],
)
async def assign_user_role(
    user_id: UUID,
    user_role: str,
    service: UserService = Depends(get_user_service),
):
    return await service.assign_role_user(user_id, user_role)
