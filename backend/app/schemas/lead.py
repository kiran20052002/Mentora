from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

LeadStage = Literal["Inquiry", "Qualified", "Trial", "Enrolled", "Lost"]
LeadSource = Literal["website", "referral", "walk_in", "social_media", "phone", "other"]

VALID_LEAD_STAGES: tuple[LeadStage, ...] = (
    "Inquiry",
    "Qualified",
    "Trial",
    "Enrolled",
    "Lost",
)

ALLOWED_STAGE_TRANSITIONS: dict[LeadStage, set[LeadStage]] = {
    "Inquiry": {"Qualified", "Trial", "Lost"},
    "Qualified": {"Inquiry", "Trial", "Enrolled", "Lost"},
    "Trial": {"Qualified", "Enrolled", "Lost"},
    "Enrolled": set(),
    "Lost": {"Inquiry", "Qualified"},
}


class LeadRecord(BaseModel):
    """Internal lead record."""

    id: str
    organization_id: str
    contact_id: str
    student_name: str
    grade: str
    subject: str
    source: LeadSource = "website"
    preferred_batch: str | None = None
    stage: LeadStage = "Inquiry"
    lost_reason: str | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class LeadPublic(BaseModel):
    """Public lead representation enriched with parent contact summary."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    contact_id: str
    contact_name: str | None = None
    contact_phone: str | None = None
    student_id: str | None = None
    student_name: str
    grade: str
    subject: str
    source: LeadSource
    preferred_batch: str | None = None
    stage: LeadStage
    lost_reason: str | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class LeadCreateRequest(BaseModel):
    """Payload to create a new lead."""

    contact_id: str
    student_name: str = Field(..., min_length=2, max_length=120)
    grade: str = Field(..., min_length=1, max_length=40)
    subject: str = Field(..., min_length=1, max_length=100)
    source: LeadSource = "website"
    preferred_batch: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("student_name", "grade", "subject")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty.")
        return stripped


class LeadUpdateRequest(BaseModel):
    """Payload to update lead fields (excluding stage transitions)."""

    contact_id: str | None = None
    student_name: str | None = Field(default=None, min_length=2, max_length=120)
    grade: str | None = Field(default=None, min_length=1, max_length=40)
    subject: str | None = Field(default=None, min_length=1, max_length=100)
    source: LeadSource | None = None
    preferred_batch: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


class LeadStageTransitionRequest(BaseModel):
    """Payload to transition a lead to a new admission pipeline stage."""

    stage: LeadStage
    lost_reason: str | None = Field(default=None, max_length=500)

    @field_validator("lost_reason")
    @classmethod
    def strip_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class PaginatedLeadsResponse(BaseModel):
    """Paginated list of leads."""

    items: list[LeadPublic]
    total: int
    page: int
    limit: int
    total_pages: int
    # Leads per stage for the same search/source filters, ignoring the stage filter.
    stage_counts: dict[str, int] = Field(default_factory=dict)
