from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

RoleType = Literal["SuperAdmin", "Admin", "Executive", "Director", "Analyst", "Engineer"]


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=4, max_length=128)
    mfa_code: str | None = Field(default=None, min_length=6, max_length=8)


class MfaCodeRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=8)


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str
    mfa_enabled: bool = False


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=4, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class TokenData(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in_minutes: int
    role: RoleType
    username: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str | None = None


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=80)
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)
    role: RoleType = "Analyst"
    organization: str | None = Field(default=None, max_length=100)
    managed_by: str | None = Field(default=None, max_length=80)
    allowed_projects: list[str] | None = None


class UserUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=5, max_length=255)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role: RoleType | None = None
    organization: str | None = Field(default=None, max_length=100)
    managed_by: str | None = Field(default=None, max_length=80)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)
    allowed_projects: list[str] | None = None


class UserOut(BaseModel):
    user_id: int
    username: str
    email: str
    full_name: str
    role: str
    organization: str = "Prometheus Corporate"
    managed_by: str | None = None
    is_active: bool
    mfa_enabled: bool = False
    allowed_projects: list[str] | None = None
    created_at: datetime
    last_login_at: datetime | None = None

    model_config = {"from_attributes": True}


class UserAuditOut(BaseModel):
    audit_id: int
    username: str
    action: str
    details: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

