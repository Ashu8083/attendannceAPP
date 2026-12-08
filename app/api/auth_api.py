from fastapi import APIRouter, BackgroundTasks, Depends, Form, Security
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer

from app.dependancy.service_dependancy import get_auth_service
from app.schemas.auth_schema import AuthResponse, RefreshAccessToken
from app.schemas.otp_schema import OTPSchema
from app.schemas.userdevice_schema import UserDeviceCreate
from app.service.auth_service import AuthService

bearer_scheme = HTTPBearer()

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/otp-login")
async def get_otp_login(
    back_ground_task: BackgroundTasks,
    email: str = Form(...),
    auth_service: AuthService = Depends(get_auth_service),
):
    auth = await auth_service.generate_otp_service(email, background_task=back_ground_task)
    if not auth:
        raise ValueError("Failed to generate OTP")
    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "message": "OTP sent successfully",
        },
    )


@auth_router.post("/otp-verify", response_model=AuthResponse)
async def verify_otp(
    otp_schema: OTPSchema,
    auth_service: AuthService = Depends(get_auth_service),
):
    user_device = UserDeviceCreate(
        device_type=otp_schema.user_device.device_type,
        device_unique_id=otp_schema.user_device.device_unique_id,
        firebaseFCM_token=otp_schema.user_device.firebaseFCM_token,
    )
    auth_response = await auth_service.verify_otp(otp_schema, user_device)
    return JSONResponse(
        status_code=200,
        content=jsonable_encoder(
            {
                "success": True,
                "message": "Verified",
                "auth": auth_response,
            }
        ),
    )


@auth_router.put("/refresh-access-token", response_model=AuthResponse)
async def refresh_access_token(
    user_auth_schema: RefreshAccessToken,
    auth_service: AuthService = Depends(get_auth_service),
):
    auth_schema = await auth_service.refresh_access_token(user_auth_schema)
    return JSONResponse(
        status_code=200,
        content=jsonable_encoder(
            {
                "success": True,
                "message": "Refreshed access token",
                "auth": auth_schema,
            }
        ),
    )


@auth_router.post("/logout")
async def logout(
    user_email: str,
    device_unique: str,
    credentials=Security(bearer_scheme),
    auth_service: AuthService = Depends(get_auth_service),
):
    auth_response = await auth_service.logout(user_email, device_unique)
    if not auth_response:
        raise ValueError("Failed to logout")
    return JSONResponse(
        status_code=200,
        content=jsonable_encoder(
            {
                "success": True,
                "message": "Logged out",
            }
        ),
    )
