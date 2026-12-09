from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class OrganizationSettings(BaseModel):
    """Configurable settings for an organization."""

    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    contact_email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=250)


class OrganizationRecord(BaseModel):
    """Internal organization record."""

    id: str
    name: str
    slug: str
    owner_id: str
    settings: OrganizationSettings = Field(default_factory=OrganizationSettings)
    created_at: datetime
    updated_at: datetime


class OrganizationPublic(BaseModel):
    """Public representation of an organization."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    owner_id: str
    settings: OrganizationSettings
    created_at: datetime
    updated_at: datetime


class OrganizationSettingsUpdateRequest(BaseModel):
    """Payload for updating organization name and/or settings."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    contact_email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=250)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Organization name must be at least 2 characters.")
        return stripped


OrgRole = Literal["owner", "member"]
