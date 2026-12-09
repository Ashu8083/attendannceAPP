import uuid
from datetime import datetime, timedelta, timezone

from jose import ExpiredSignatureError, JWTError, jwt

from app.core.config import get_settings
from app.exceptions.custom_exception import AccessTokenExpired, TokenInValid

settings = get_settings()

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 7


def create_access_token(
    user_id,
    user_role,
    organisation_id: uuid.UUID | None,
    employee_id: uuid.UUID | None,
    permissions: list[str] | set[str] | tuple[str, ...] | None = None,
) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {
        "user_id": str(user_id),
        "system_role": user_role.value if hasattr(user_role, "value") else user_role,
        "organisation_id": str(organisation_id) if organisation_id else None,
        "employee_id": str(employee_id) if employee_id else None,
        "token_type": "access",
        "exp": expire,
    }
    if permissions is not None:
        payload["permissions"] = sorted({str(perm) for perm in permissions})
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(
    user_id,
    user_role,
    organisation_id: uuid.UUID | None,
):
    expire = datetime.now(timezone.utc) + timedelta(
        days=REFRESH_TOKEN_EXPIRE_DAYS
    )
    refresh_token_expiration_time = expire.replace(tzinfo=None)

    payload = {
        "user_id": str(user_id),
        "organisation_id": str(organisation_id) if organisation_id else None,
        "system_role": user_role.value if hasattr(user_role, "value") else user_role,
        "token_type": "refresh",
        "exp": expire,
    }
    return refresh_token_expiration_time, jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )
    except ExpiredSignatureError as exc:
        raise AccessTokenExpired() from exc
    except JWTError as exc:
        raise TokenInValid() from exc
