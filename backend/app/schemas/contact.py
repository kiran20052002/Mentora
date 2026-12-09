from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ContactRecord(BaseModel):
    """Internal parent contact record."""

    id: str
    organization_id: str
    parent_name: str
    email: EmailStr | None = None
    phone: str
    notes: str | None = None
    student_names: list[str] = Field(default_factory=list)
    is_archived: bool = False
    created_at: datetime
    updated_at: datetime


class ContactPublic(BaseModel):
    """Public parent contact representation."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    parent_name: str
    email: EmailStr | None = None
    phone: str
    notes: str | None = None
    student_names: list[str] = Field(default_factory=list)
    lead_count: int = 0
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class ContactCreateRequest(BaseModel):
    """Payload to create a parent contact."""

    parent_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr | None = None
    phone: str = Field(..., min_length=5, max_length=30)
    notes: str | None = Field(default=None, max_length=2000)
    student_names: list[str] = Field(default_factory=list)

    @field_validator("parent_name", "phone")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty.")
        return stripped

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        return str(value).strip().lower() if value else None

    @field_validator("student_names")
    @classmethod
    def clean_student_names(cls, value: list[str]) -> list[str]:
        return [s.strip() for s in value if s and s.strip()]


class ContactUpdateRequest(BaseModel):
    """Payload to update a parent contact."""

    parent_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=5, max_length=30)
    notes: str | None = Field(default=None, max_length=2000)
    student_names: list[str] | None = None
    is_archived: bool | None = None

    @field_validator("parent_name", "phone")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty.")
        return stripped

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        return str(value).strip().lower() if value else None

    @field_validator("student_names")
    @classmethod
    def clean_student_names(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return [s.strip() for s in value if s and s.strip()]


class PaginatedContactsResponse(BaseModel):
    """Paginated list of parent contacts."""

    items: list[ContactPublic]
    total: int
    page: int
    limit: int
    total_pages: int
