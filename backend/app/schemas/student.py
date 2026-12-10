from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

StudentLifecycleStatus = Literal["Active", "Paused", "Discontinued", "Completed"]


class StudentRecord(BaseModel):
    """Internal enrolled student record."""

    id: str
    organization_id: str
    lead_id: str
    contact_id: str
    student_name: str
    grade: str
    subject: str
    batch: str | None = None
    lifecycle_status: StudentLifecycleStatus = "Active"
    notes: str | None = None
    enrolled_at: datetime
    created_at: datetime
    updated_at: datetime


class StudentPublic(BaseModel):
    """Public student representation enriched with parent contact details."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    lead_id: str
    contact_id: str
    contact_name: str | None = None
    contact_phone: str | None = None
    student_name: str
    grade: str
    subject: str
    batch: str | None = None
    lifecycle_status: StudentLifecycleStatus
    notes: str | None = None
    enrolled_at: datetime
    created_at: datetime
    updated_at: datetime


class ConvertLeadRequest(BaseModel):
    """Optional overrides when converting a qualified/trial lead into an Active student."""

    batch: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=1000)


class StudentUpdateRequest(BaseModel):
    """Editable student fields: lifecycle status and tutor notes."""

    lifecycle_status: StudentLifecycleStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)
