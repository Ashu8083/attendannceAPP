from datetime import datetime
from uuid import UUID

from app.core.logging_config import logger
from app.enums.token_schema import TokenSchema
from app.exceptions.custom_exception import TokenInValid
from app.models.token import Token
from app.models.userdevice_details import UserDeviceDetails
from app.repo.token_repo import TokenRepo
from app.repo.user_device_repo import UserDeviceDetailRepo
from app.schemas.userdevice_schema import UserDeviceCreate


class UserDeviceAndTokenService:
    def __init__(self, user_device_repo: UserDeviceDetailRepo, token_repo: TokenRepo):
        self.user_device_repo = user_device_repo
        self.token_repo = token_repo

    async def create_user_device_and_token(
        self,
        user_id: UUID,
        create_user_device: UserDeviceCreate,
        token_schema: TokenSchema,
    ):
        user_device = await self.user_device_repo.get_by_user_and_device_id(
            user_id=user_id,
            device_unique_id=create_user_device.device_unique_id,
        )

        if user_device:
            user_device.last_login = datetime.now()
            user_device.logout_time = None
            user_device.is_login = True
            user_device.device_type = (
                create_user_device.device_type.value
                if hasattr(create_user_device.device_type, "value")
                else create_user_device.device_type
            )
            user_device.firebase_fcm_token = create_user_device.firebaseFCM_token
            await self.user_device_repo.flush_update(user_device)
        else:
            device_model = UserDeviceDetails(
                user_id=user_id,
                device_unique_id=create_user_device.device_unique_id,
                device_type=(
                    create_user_device.device_type.value
                    if hasattr(create_user_device.device_type, "value")
                    else create_user_device.device_type
                ),
                firebase_fcm_token=create_user_device.firebaseFCM_token,
                last_login=datetime.now(),
                is_login=True,
            )
            user_device = await self.user_device_repo.create(device_model)

        active_token = await self.token_repo.get_user_active_token(
            user_id=user_id,
            device_id=user_device.id,
        )
        if active_token:
            active_token.is_revoked = True

        new_token = Token(
            user_id=token_schema.user_id,
            device_id=user_device.id,
            refresh_token=token_schema.refresh_token,
            expires_at=token_schema.expires_at,
        )
        created_token = await self.token_repo.create(new_token)
        logger.info("Created new user token for user %s", user_id)
        return user_device, created_token

    async def make_logout_and_revoke_refresh_token(self, user_id: UUID, device_unique: UUID | str):
        user_device = await self.user_device_repo.get_user_active_device(
            user_id=user_id,
            device_unique_id=device_unique,
        )
        if not user_device:
            raise TokenInValid()

        user_device.is_login = False
        user_device.logout_time = datetime.now()

        refresh_token = await self.token_repo.get_user_active_token(
            user_id=user_id,
            device_id=user_device.id,
        )
        if refresh_token:
            refresh_token.is_revoked = True
        return refresh_token, user_device

    async def get_user_active_device(self, user_id: UUID, device_unique_id: UUID):
        return await self.user_device_repo.get_user_active_device(
            user_id=user_id,
            device_unique_id=device_unique_id,
        )
