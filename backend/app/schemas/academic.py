from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator


class TestRecord(BaseModel):
    id: str
    organization_id: str
    batch_id: str
    title: str
    test_date: date
    max_marks: float
    description: str | None = None
    assigned_by: str
    created_at: datetime
    updated_at: datetime


class TestPublic(TestRecord):
    model_config = ConfigDict(from_attributes=True)

    batch_name: str
    result_count: int = 0


class TestCreateRequest(BaseModel):
    batch_id: str
    title: str = Field(..., min_length=1, max_length=120)
    test_date: date
    max_marks: float = Field(..., gt=0, le=100000)
    description: str | None = Field(default=None, max_length=1000)


class TestUpdateRequest(BaseModel):
    batch_id: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    test_date: date | None = None
    max_marks: float | None = Field(default=None, gt=0, le=100000)
    description: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def reject_null_updates(self) -> "TestUpdateRequest":
        for field in self.model_fields_set - {"description"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class TestResultRecord(BaseModel):
    id: str
    organization_id: str
    test_id: str
    batch_id: str
    student_id: str
    marks: float
    percentage: float
    recorded_by: str
    recorded_at: datetime
    updated_at: datetime


class TestResultPublic(TestResultRecord):
    model_config = ConfigDict(from_attributes=True)

    student_name: str
    test_title: str
    test_date: date
    max_marks: float


class TestResultCreateRequest(BaseModel):
    student_id: str
    marks: float = Field(..., ge=0)


class TestResultUpdateRequest(BaseModel):
    marks: float = Field(..., ge=0)


class PerformancePoint(BaseModel):
    test_id: str
    test_title: str
    test_date: date
    marks: float
    max_marks: float
    percentage: float


class StudentPerformance(BaseModel):
    student_id: str
    student_name: str
    average_percentage: float
    trend: list[PerformancePoint]