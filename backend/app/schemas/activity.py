from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

ActivityType = Literal[
    "note",
    "call",
    "email",
    "meeting",
    "trial_event",
    "stage_change",
]
ActivityEntityType = Literal["contact", "lead"]


class ActivityRecord(BaseModel):
    """Internal chronological activity log entry."""

    id: str
    organization_id: str
    entity_type: ActivityEntityType
    entity_id: str
    contact_id: str | None = None
    lead_id: str | None = None
    type: ActivityType
    title: str
    description: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_by_id: str
    created_by_name: str
    created_at: datetime


class ActivityPublic(BaseModel):
    """Public activity log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    entity_type: ActivityEntityType
    entity_id: str
    contact_id: str | None = None
    lead_id: str | None = None
    type: ActivityType
    title: str
    description: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_by_id: str
    created_by_name: str
    created_at: datetime


class ActivityCreateRequest(BaseModel):
    """Payload to record a manual activity (note, call, email, meeting, trial_event)."""

    type: Literal["note", "call", "email", "meeting", "trial_event"]
    title: str = Field(..., min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("Title must be at least 2 characters.")
        return stripped
