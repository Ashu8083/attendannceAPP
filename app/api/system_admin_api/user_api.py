from uuid import UUID

from fastapi import APIRouter, Depends

from app.dependancy.service_dependancy import get_user_service
from app.schemas.user import UserCreation, UserDetailsRespone
from app.service.user_service import UserService

user_router = APIRouter(prefix="/user", tags=["user"])


@user_router.post("/create-user", response_model=UserDetailsRespone)
async def create_user(
    user_data: UserCreation,
    service: UserService = Depends(get_user_service),
):
    return await service.create_user_service(user_data)


@user_router.put("/update-user")
async def update_user():
    return None


@user_router.get("/get-user/{user_email}", response_model=UserDetailsRespone)
async def get_user(
    user_email: str,
    service: UserService = Depends(get_user_service),
):
    return await service.get_user(user_email)


@user_router.get("/user-status")
async def get_user_status():
    return None


@user_router.post("/get_user_role_permissions")
async def get_user_role_permissions(useremail: str):
    return None


@user_router.get("/get-user-by-account-scope", response_model=list[UserDetailsRespone])
async def get_user_account_scope(
    account_scope: str,
    service: UserService = Depends(get_user_service),
):
    return await service.get_user_by_account_scope(account_scope)


@user_router.post("/assign-user-role")
async def assign_user_role(
    user_id: UUID,
    user_role: str,
    service: UserService = Depends(get_user_service),
):
    return await service.assign_role_user(user_id, user_role)
