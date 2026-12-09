from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

AttendanceStatus = Literal["Present", "Absent", "Late"]


class AttendanceSessionRecord(BaseModel):
    id: str
    organization_id: str
    batch_id: str
    session_date: date
    topic: str | None = None
    created_by: str
    created_at: datetime


class AttendanceSessionPublic(AttendanceSessionRecord):
    model_config = ConfigDict(from_attributes=True)

    batch_name: str
    record_count: int = 0
    attendance_percentage: float = 0


class AttendanceSessionCreateRequest(BaseModel):
    batch_id: str
    session_date: date
    topic: str | None = Field(default=None, max_length=200)


class AttendanceEntryRecord(BaseModel):
    id: str
    organization_id: str
    session_id: str
    batch_id: str
    student_id: str
    status: AttendanceStatus
    marked_by: str
    marked_at: datetime


class AttendanceEntryPublic(AttendanceEntryRecord):
    model_config = ConfigDict(from_attributes=True)

    student_name: str
    session_date: date
    batch_name: str


class AttendanceEntryCreateRequest(BaseModel):
    student_id: str
    status: AttendanceStatus


class AttendanceEntryUpdateRequest(BaseModel):
    status: AttendanceStatus


class AttendanceSummary(BaseModel):
    total_sessions: int
    marked_entries: int
    present_count: int
    absent_count: int
    late_count: int
    attendance_percentage: float