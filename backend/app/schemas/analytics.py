from datetime import date
from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.activity import ActivityPublic


AnalyticsReportType = Literal["lead_sources", "fees", "attendance", "academics"]


class AttendanceOverview(BaseModel):
    sessions: int
    marked_entries: int
    present_count: int
    late_count: int
    absent_count: int
    attendance_percentage: float


class UpcomingTrial(BaseModel):
    id: str
    student_name: str
    scheduled_date: date
    scheduled_time: str
    subject: str
    batch: str
    assigned_tutor: str


class DashboardAnalytics(BaseModel):
    from_date: date | None
    to_date: date | None
    active_students: int
    new_inquiries: int
    enrolled_leads: int
    admission_conversion_rate: float
    admission_conversion_numerator: int
    admission_conversion_denominator: int
    upcoming_trials: list[UpcomingTrial]
    upcoming_trial_count: int
    outstanding_fees: float
    collected_revenue: float
    attendance: AttendanceOverview
    recent_activities: list[ActivityPublic]


class AnalyticsReport(BaseModel):
    report_type: AnalyticsReportType
    from_date: date | None
    to_date: date | None
    filters: dict[str, str | None]
    description: str
    metrics: dict[str, int | float]
    columns: list[str]
    rows: list[dict[str, Any]]
    chart_rows: list[dict[str, Any]]
