from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr

from app.enums.scops import AccountType
from app.enums.user_status_enums import UserStatus
from app.schemas.organisation_schema import OrganisationNameResponse


class UserCreation(BaseModel):
    full_name: str
    email: EmailStr
    organisation_code: str | None = None
    role_name: Optional[str] = "SYSTEM_VIEWER"
    account_type: Optional[AccountType] = AccountType.ORGANISATION


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    password_hash: Optional[str] = None
    account_type: Optional[AccountType] = None


class UserStatusUpdate(BaseModel):
    status: UserStatus


class UserUpdatePassword(BaseModel):
    email: EmailStr
    password_hash: str


class UserDetailsRespone(BaseModel):
    full_name: str
    email: EmailStr
    account_type: Optional[AccountType]
    status: UserStatus
    organisation: Optional[OrganisationNameResponse] = None

    model_config = ConfigDict(from_attributes=True)
