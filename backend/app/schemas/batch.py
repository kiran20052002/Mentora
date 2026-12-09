from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class BatchRecord(BaseModel):
    id: str
    organization_id: str
    name: str
    subject: str
    grade: str
    schedule: str
    capacity: int
    assigned_tutor: str
    created_at: datetime
    updated_at: datetime


class BatchPublic(BatchRecord):
    model_config = ConfigDict(from_attributes=True)

    enrolled_student_count: int = 0
    student_ids: list[str] = Field(default_factory=list)


class BatchCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    subject: str = Field(..., min_length=1, max_length=100)
    grade: str = Field(..., min_length=1, max_length=40)
    schedule: str = Field(..., min_length=1, max_length=200)
    capacity: int = Field(..., ge=1, le=500)
    assigned_tutor: str = Field(..., min_length=2, max_length=120)

    @field_validator("name", "subject", "grade", "schedule", "assigned_tutor")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty.")
        return stripped


class BatchUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    subject: str | None = Field(default=None, min_length=1, max_length=100)
    grade: str | None = Field(default=None, min_length=1, max_length=40)
    schedule: str | None = Field(default=None, min_length=1, max_length=200)
    capacity: int | None = Field(default=None, ge=1, le=500)
    assigned_tutor: str | None = Field(default=None, min_length=2, max_length=120)

    @field_validator("name", "subject", "grade", "schedule", "assigned_tutor")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty.")
        return stripped

    @model_validator(mode="after")
    def reject_null_updates(self) -> "BatchUpdateRequest":
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class BatchStudentAssignmentRequest(BaseModel):
    student_id: str