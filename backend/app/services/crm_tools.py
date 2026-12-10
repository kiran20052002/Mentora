from datetime import datetime, timedelta, timezone
import json
from typing import Literal

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from app.repositories.store import InMemoryStore
from app.schemas.lead import LeadSource, LeadStage


class LeadSearchArgs(BaseModel):
    stage: LeadStage | None = None
    source: LeadSource | None = None
    limit: int = Field(default=10, ge=1, le=20)


class StudentSearchArgs(BaseModel):
    search: str = Field(..., min_length=2, max_length=100)
    limit: int = Field(default=10, ge=1, le=20)


class TrialSearchArgs(BaseModel):
    status: Literal["Scheduled", "Completed", "Cancelled", "No-show"] | None = None
    limit: int = Field(default=10, ge=1, le=20)


class StudentIdArgs(BaseModel):
    student_id: str = Field(..., min_length=1, max_length=100)


class AttendanceArgs(StudentIdArgs):
    days: int = Field(default=30, ge=7, le=90)


class AttendanceSearchArgs(BaseModel):
    threshold: float = Field(default=75, ge=0, le=100)
    comparison: Literal["above", "at_or_above", "below", "at_or_below"] = "above"
    days: int = Field(default=30, ge=7, le=90)
    limit: int = Field(default=20, ge=1, le=100)


class CRMToolFactory:
    """Create read-only tools whose data access is pinned to one authenticated org."""

    def __init__(self, *, store: InMemoryStore, org_id: str) -> None:
        self._store = store
        self._org_id = org_id

    def create_tools(self) -> list[BaseTool]:
        store = self._store
        org_id = self._org_id

        @tool("search_leads", args_schema=LeadSearchArgs)
        def search_leads(
            stage: LeadStage | None = None,
            source: LeadSource | None = None,
            limit: int = 10,
        ) -> str:
            """Find recent organization leads by admission stage or lead source."""
            items, total, _ = store.list_leads(
                org_id=org_id,
                stage=stage,
                source=source,
                page=1,
                limit=limit,
            )
            records = [
                {
                    "id": item.id,
                    "student_name": item.student_name,
                    "grade": item.grade,
                    "subject": item.subject,
                    "stage": item.stage,
                    "source": item.source,
                }
                for item in items
            ]
            return _tool_result(
                filters={"stage": stage, "source": source, "limit": limit},
                records=records,
                total=total,
            )

        @tool("search_students", args_schema=StudentSearchArgs)
        def search_students(search: str, limit: int = 10) -> str:
            """Find active or former students by student name, grade, or subject."""
            records = store.list_students(
                org_id=org_id,
                search=search,
                limit=limit,
            )
            return _tool_result(
                filters={"search": search, "limit": limit},
                records=[
                    {
                        "id": item.id,
                        "student_name": item.student_name,
                        "grade": item.grade,
                        "subject": item.subject,
                        "batch": item.batch,
                        "lifecycle_status": item.lifecycle_status,
                    }
                    for item in records
                ],
                total=len(records),
            )

        @tool("search_trials", args_schema=TrialSearchArgs)
        def search_trials(
            status: Literal["Scheduled", "Completed", "Cancelled", "No-show"] | None = None,
            limit: int = 10,
        ) -> str:
            """List the most relevant trials in the authenticated organization."""
            trials = store.list_trials(org_id=org_id, status_filter=status)[:limit]
            return _tool_result(
                filters={"status": status, "limit": limit},
                records=[
                    {
                        "id": item.id,
                        "student_name": item.student_name,
                        "scheduled_date": item.scheduled_date.isoformat(),
                        "scheduled_time": item.scheduled_time,
                        "subject": item.subject,
                        "status": item.status,
                        "outcome": item.outcome,
                    }
                    for item in trials
                ],
                total=len(trials),
            )

        @tool("get_student_fees", args_schema=StudentIdArgs)
        def get_student_fees(student_id: str) -> str:
            """Read fee balances for one student in the authenticated organization."""
            student = store.get_student_public_for_org(
                student_id=student_id, org_id=org_id
            )
            all_fees = store.list_fees(org_id=org_id, student_id=student.id)
            fees = all_fees[:50]
            return _tool_result(
                filters={"student_id": student_id},
                records=[
                    {
                        "fee_id": fee.id,
                        "title": fee.title,
                        "amount": fee.amount,
                        "total_paid": fee.total_paid,
                        "outstanding_amount": fee.outstanding_amount,
                        "status": fee.status,
                    }
                    for fee in fees
                ],
                total=len(all_fees),
            )

        @tool("get_student_attendance", args_schema=AttendanceArgs)
        def get_student_attendance(student_id: str, days: int = 30) -> str:
            """Read a student's attendance entries over a bounded recent period."""
            student = store.get_student_public_for_org(
                student_id=student_id, org_id=org_id
            )
            to_date = datetime.now(timezone.utc).date()
            from_date = to_date - timedelta(days=days - 1)
            entries = store.list_attendance_entries(
                org_id=org_id,
                student_id=student.id,
                from_date=from_date,
                to_date=to_date,
            )[:50]
            return _tool_result(
                filters={
                    "student_id": student_id,
                    "from_date": from_date.isoformat(),
                    "to_date": to_date.isoformat(),
                    "limit": 50,
                },
                records=[
                    {
                        "date": item.session_date.isoformat(),
                        "status": item.status,
                        "batch": item.batch_name,
                    }
                    for item in entries
                ],
                total=len(entries),
            )

        @tool("search_students_by_attendance", args_schema=AttendanceSearchArgs)
        def search_students_by_attendance(
            threshold: float = 75,
            comparison: Literal["above", "at_or_above", "below", "at_or_below"] = "above",
            days: int = 30,
            limit: int = 20,
        ) -> str:
            """List students whose attendance percentage matches a threshold over the recent period."""
            to_date = datetime.now(timezone.utc).date()
            from_date = to_date - timedelta(days=days - 1)
            results: list[dict[str, object]] = []

            for student in store.list_students(org_id=org_id):
                summary = store.attendance_summary(
                    org_id=org_id,
                    student_id=student.id,
                    from_date=from_date,
                    to_date=to_date,
                )
                if summary.marked_entries == 0:
                    continue

                percentage = summary.attendance_percentage
                matches = {
                    "above": percentage > threshold,
                    "at_or_above": percentage >= threshold,
                    "below": percentage < threshold,
                    "at_or_below": percentage <= threshold,
                }[comparison]
                if matches:
                    results.append(
                        {
                            "student_id": student.id,
                            "student_name": student.student_name,
                            "grade": student.grade,
                            "attendance_percentage": percentage,
                            "marked_entries": summary.marked_entries,
                            "present_count": summary.present_count,
                            "late_count": summary.late_count,
                            "absent_count": summary.absent_count,
                        }
                    )

            results.sort(
                key=lambda record: (
                    -float(record["attendance_percentage"]),
                    str(record["student_name"]),
                )
            )
            records = results[:limit]
            return _tool_result(
                filters={
                    "threshold": threshold,
                    "comparison": comparison,
                    "from_date": from_date.isoformat(),
                    "to_date": to_date.isoformat(),
                    "limit": limit,
                },
                records=records,
                total=len(results),
            )

        @tool("get_student_performance", args_schema=StudentIdArgs)
        def get_student_performance(student_id: str) -> str:
            """Read a student's test marks and dated performance trend."""
            performance = store.get_student_performance(
                student_id=student_id, org_id=org_id
            )
            return _tool_result(
                filters={"student_id": student_id},
                records=[
                    {
                        "test_id": point.test_id,
                        "test_title": point.test_title,
                        "test_date": point.test_date.isoformat(),
                        "percentage": point.percentage,
                    }
                    for point in performance.trend[-20:]
                ],
                total=len(performance.trend),
                average_percentage=performance.average_percentage,
            )

        @tool
        def get_organization_fee_summary() -> str:
            """Read the authenticated organization's collected and outstanding totals."""
            summary = store.get_fee_summary(org_id=org_id)
            return _tool_result(
                filters={},
                records=[
                    {
                        "collected_revenue": summary.collected_revenue,
                        "outstanding_fees": summary.outstanding_fees,
                    }
                ],
                total=1,
            )

        return [
            search_leads,
            search_students,
            search_trials,
            get_student_fees,
            get_student_attendance,
            search_students_by_attendance,
            get_student_performance,
            get_organization_fee_summary,
        ]


def _tool_result(
    *,
    filters: dict[str, object],
    records: list[dict[str, object]],
    total: int,
    **metrics: object,
) -> str:
    return json.dumps(
        {
            "filters": filters,
            "records": records,
            "total": total,
            "metrics": metrics,
        },
        ensure_ascii=True,
    )
