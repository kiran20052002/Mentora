from datetime import date, datetime
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

TrialStatus = Literal["Scheduled", "Completed", "Cancelled", "No-show"]
TrialOutcome = Literal["interested", "follow_up", "not_interested", "enrolled"]

_TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class TrialRecord(BaseModel):
    """Internal trial class record."""

    id: str
    organization_id: str
    lead_id: str
    scheduled_date: date
    scheduled_time: str
    subject: str
    batch: str
    assigned_tutor: str
    status: TrialStatus = "Scheduled"
    attendance: bool | None = None
    tutor_feedback: str | None = None
    parent_feedback: str | None = None
    outcome: TrialOutcome | None = None
    follow_up_date: date | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class TrialPublic(BaseModel):
    """Public trial class representation enriched with lead and contact details."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str
    lead_id: str
    student_name: str | None = None
    contact_id: str | None = None
    contact_name: str | None = None
    scheduled_date: date
    scheduled_time: str
    subject: str
    batch: str
    assigned_tutor: str
    status: TrialStatus
    attendance: bool | None = None
    tutor_feedback: str | None = None
    parent_feedback: str | None = None
    outcome: TrialOutcome | None = None
    follow_up_date: date | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class TrialCreateRequest(BaseModel):
    """Payload to schedule a trial class."""

    lead_id: str
    scheduled_date: date
    scheduled_time: str
    subject: str = Field(..., min_length=1, max_length=100)
    batch: str = Field(..., min_length=1, max_length=100)
    assigned_tutor: str = Field(..., min_length=2, max_length=100)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("scheduled_time")
    @classmethod
    def validate_time(cls, value: str) -> str:
        stripped = value.strip()
        if not _TIME_PATTERN.match(stripped):
            raise ValueError("scheduled_time must be in HH:MM 24-hour format.")
        return stripped

    @field_validator("subject", "batch", "assigned_tutor")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty.")
        return stripped


class TrialUpdateRequest(BaseModel):
    """Payload to update or reschedule a trial class."""

    scheduled_date: date | None = None
    scheduled_time: str | None = None
    subject: str | None = Field(default=None, min_length=1, max_length=100)
    batch: str | None = Field(default=None, min_length=1, max_length=100)
    assigned_tutor: str | None = Field(default=None, min_length=2, max_length=100)
    status: TrialStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("scheduled_time")
    @classmethod
    def validate_time(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not _TIME_PATTERN.match(stripped):
            raise ValueError("scheduled_time must be in HH:MM 24-hour format.")
        return stripped


class TrialOutcomeRequest(BaseModel):
    """Payload to record trial attendance, feedback, outcome, and follow-up date."""

    status: Literal["Completed", "No-show"] = "Completed"
    attendance: bool
    tutor_feedback: str | None = Field(default=None, max_length=1500)
    parent_feedback: str | None = Field(default=None, max_length=1500)
    outcome: TrialOutcome
    follow_up_date: date | None = None
