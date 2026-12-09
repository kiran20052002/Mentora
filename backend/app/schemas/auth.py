from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.organization import OrgRole, OrganizationPublic


class UserRecord(BaseModel):
    """Internal user record including password hash."""

    id: str
    name: str
    email: EmailStr
    hashed_password: str
    organization_id: str
    role: OrgRole = "owner"
    is_active: bool = True
    created_at: datetime


class UserPublic(BaseModel):
    """Public representation of a user (never exposes password hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: EmailStr
    organization_id: str
    role: OrgRole
    is_active: bool
    created_at: datetime


class RegisterRequest(BaseModel):
    """Payload for user registration and automatic organization onboarding."""

    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    organization_name: str | None = Field(default=None, min_length=2, max_length=120)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return stripped

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError(
                "Password must contain at least one letter and one number."
            )
        return value

    @field_validator("organization_name")
    @classmethod
    def validate_org_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Organization name must be at least 2 characters.")
        return stripped


class LoginRequest(BaseModel):
    """Payload for user login."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class AuthResponse(BaseModel):
    """Authentication response containing bearer token, user, and organization."""

    access_token: str
    token_type: str = "bearer"
    user: UserPublic
    organization: OrganizationPublic


class MeResponse(BaseModel):
    """Current authenticated session context."""

    user: UserPublic
    organization: OrganizationPublic
