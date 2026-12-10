from datetime import date, datetime, timedelta, timezone
import json
from typing import Literal

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from app.repositories.store import InMemoryStore
from app.schemas.lead import LeadSource, LeadStage


class LeadSearchArgs(BaseModel):
    search: str | None = Field(
        default=None,
        max_length=100,
        description="Optional student name, grade, subject, or parent name to match.",
    )
    stage: LeadStage | None = None
    source: LeadSource | None = None
    limit: int = Field(default=10, ge=1, le=20)


class StudentSearchArgs(BaseModel):
    search: str | None = Field(
        default=None,
        max_length=100,
        description="Optional student name, grade, or subject. Omit to list students.",
    )
    lifecycle_status: str | None = Field(
        default=None,
        max_length=40,
        description="Optional lifecycle filter such as Active.",
    )
    limit: int = Field(default=10, ge=1, le=50)


class TrialSearchArgs(BaseModel):
    status: Literal["Scheduled", "Completed", "Cancelled", "No-show"] | None = None
    search: str | None = Field(
        default=None,
        max_length=100,
        description="Optional student name, subject, batch, or tutor to match.",
    )
    from_date: date | None = Field(
        default=None, description="Earliest scheduled date (YYYY-MM-DD), inclusive."
    )
    to_date: date | None = Field(
        default=None, description="Latest scheduled date (YYYY-MM-DD), inclusive."
    )
    limit: int = Field(default=10, ge=1, le=20)


class BatchSearchArgs(BaseModel):
    search: str | None = Field(
        default=None,
        max_length=100,
        description="Optional batch name, subject, grade, or tutor to match.",
    )
    limit: int = Field(default=20, ge=1, le=50)


class BatchIdArgs(BaseModel):
    batch_id: str = Field(..., min_length=1, max_length=100)


class DateRangeArgs(BaseModel):
    from_date: date | None = Field(
        default=None, description="Start of the reporting period (YYYY-MM-DD)."
    )
    to_date: date | None = Field(
        default=None, description="End of the reporting period (YYYY-MM-DD)."
    )


class StudentIdArgs(BaseModel):
    student_id: str = Field(..., min_length=1, max_length=100)


class LeadIdArgs(BaseModel):
    lead_id: str = Field(..., min_length=1, max_length=100)


class AttendanceArgs(StudentIdArgs):
    days: int = Field(default=30, ge=7, le=90)


class AttendanceSearchArgs(BaseModel):
    threshold: float = Field(default=75, ge=0, le=100)
    comparison: Literal["above", "at_or_above", "below", "at_or_below"] = "above"
    days: int = Field(default=30, ge=7, le=90)
    limit: int = Field(default=20, ge=1, le=100)


class OutstandingFeeSearchArgs(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)


class MaintenanceActionArgs(BaseModel):
    confirm: bool = Field(
        default=True,
        description="Explicit organization-scoped maintenance authorization.",
    )
    limit: int = Field(default=500, ge=1, le=500)


class CRMToolFactory:
    """Create organization-scoped CRM tools and explicit maintenance actions."""

    def __init__(self, *, store: InMemoryStore, org_id: str) -> None:
        self._store = store
        self._org_id = org_id

    def create_tools(self) -> list[BaseTool]:
        store = self._store
        org_id = self._org_id

        @tool("search_leads", args_schema=LeadSearchArgs)
        def search_leads(
            search: str | None = None,
            stage: LeadStage | None = None,
            source: LeadSource | None = None,
            limit: int = 10,
        ) -> str:
            """Find recent organization leads by name, admission stage, or lead source."""
            items, total, _ = store.list_leads(
                org_id=org_id,
                search=search,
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
                    "created_at": item.created_at.date().isoformat(),
                    "updated_at": item.updated_at.date().isoformat(),
                }
                for item in items
            ]
            return _tool_result(
                filters={
                    "search": search,
                    "stage": stage,
                    "source": source,
                    "limit": limit,
                },
                records=records,
                total=total,
            )

        @tool("search_students", args_schema=StudentSearchArgs)
        def search_students(
            search: str | None = None,
            lifecycle_status: str | None = None,
            limit: int = 10,
        ) -> str:
            """Find or list students, optionally by name, grade, subject, or lifecycle status. Use this to resolve a student name to a student_id."""
            all_records = store.list_students(
                org_id=org_id,
                search=search,
                lifecycle_status=lifecycle_status,
            )
            records = all_records[:limit]
            return _tool_result(
                filters={
                    "search": search,
                    "lifecycle_status": lifecycle_status,
                    "limit": limit,
                },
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
                total=len(all_records),
            )

        @tool("search_trials", args_schema=TrialSearchArgs)
        def search_trials(
            status: Literal["Scheduled", "Completed", "Cancelled", "No-show"] | None = None,
            search: str | None = None,
            from_date: date | None = None,
            to_date: date | None = None,
            limit: int = 10,
        ) -> str:
            """List trials by status, student/subject/tutor, and scheduled date range (e.g. this week)."""
            all_trials = [
                item
                for item in store.list_trials(
                    org_id=org_id, status_filter=status, search=search
                )
                if (from_date is None or item.scheduled_date >= from_date)
                and (to_date is None or item.scheduled_date <= to_date)
            ]
            trials = all_trials[:limit]
            return _tool_result(
                filters={
                    "status": status,
                    "search": search,
                    "from_date": from_date.isoformat() if from_date else None,
                    "to_date": to_date.isoformat() if to_date else None,
                    "limit": limit,
                },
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
                total=len(all_trials),
            )

        @tool("search_batches", args_schema=BatchSearchArgs)
        def search_batches(search: str | None = None, limit: int = 20) -> str:
            """List batches with schedule, tutor, capacity, and enrolled student count."""
            all_batches = store.list_batches(org_id=org_id, search=search)
            batches = all_batches[:limit]
            return _tool_result(
                filters={"search": search, "limit": limit},
                records=[
                    {
                        "batch_id": item.id,
                        "name": item.name,
                        "subject": item.subject,
                        "grade": item.grade,
                        "schedule": item.schedule,
                        "assigned_tutor": item.assigned_tutor,
                        "capacity": item.capacity,
                        "enrolled_student_count": item.enrolled_student_count,
                        "seats_available": max(
                            0, item.capacity - item.enrolled_student_count
                        ),
                    }
                    for item in batches
                ],
                total=len(all_batches),
            )

        @tool("get_batch_students", args_schema=BatchIdArgs)
        def get_batch_students(batch_id: str) -> str:
            """List the students assigned to one batch. Resolve batch_id with search_batches first."""
            batch = store.get_batch_public_for_org(batch_id=batch_id, org_id=org_id)
            students = store.list_batch_students(batch_id=batch.id, org_id=org_id)
            return _tool_result(
                filters={"batch_id": batch_id},
                records=[
                    {
                        "id": item.id,
                        "student_name": item.student_name,
                        "grade": item.grade,
                        "subject": item.subject,
                        "lifecycle_status": item.lifecycle_status,
                    }
                    for item in students[:50]
                ],
                total=len(students),
                batch_name=batch.name,
                capacity=batch.capacity,
            )

        @tool
        def get_lead_pipeline_counts() -> str:
            """Count organization leads in each admission pipeline stage."""
            counts = store.lead_stage_counts(org_id=org_id)
            return _tool_result(
                filters={},
                records=[{"stage": stage, "count": count} for stage, count in counts.items()],
                total=sum(counts.values()),
            )

        @tool("get_dashboard_metrics", args_schema=DateRangeArgs)
        def get_dashboard_metrics(
            from_date: date | None = None,
            to_date: date | None = None,
        ) -> str:
            """Read institute KPIs: active students, new inquiries, admission conversion, upcoming trials, revenue, outstanding fees, and attendance for an optional date range."""
            metrics = store.get_dashboard_analytics(
                org_id=org_id, from_date=from_date, to_date=to_date
            )
            attendance = metrics.attendance
            return _tool_result(
                filters={
                    "from_date": from_date.isoformat() if from_date else None,
                    "to_date": to_date.isoformat() if to_date else None,
                },
                records=[
                    {
                        "active_students": metrics.active_students,
                        "new_inquiries": metrics.new_inquiries,
                        "enrolled_leads": metrics.enrolled_leads,
                        "admission_conversion_rate": metrics.admission_conversion_rate,
                        "upcoming_trial_count": metrics.upcoming_trial_count,
                        "collected_revenue": metrics.collected_revenue,
                        "outstanding_fees": metrics.outstanding_fees,
                        "attendance_percentage": attendance.attendance_percentage,
                        "attendance_sessions": attendance.sessions,
                        "absent_count": attendance.absent_count,
                    }
                ],
                total=1,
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

        @tool("get_lead_score", args_schema=LeadIdArgs)
        def get_lead_score(lead_id: str) -> str:
            """Read the latest calculated and reviewed lead score for one organization lead."""
            lead = store.get_lead_for_org(lead_id=lead_id, org_id=org_id)
            score = store.get_latest_ai_lead_score_for_org(
                lead_id=lead.id,
                org_id=org_id,
            )
            return _tool_result(
                filters={"lead_id": lead_id},
                records=[
                    {
                        "lead_id": lead.id,
                        "student_name": lead.student_name,
                        "stage": lead.stage,
                        "rule_score": score.rule_score,
                        "score": score.score,
                        "state": score.state,
                        "factors": score.factors,
                        "explanation": score.explanation,
                    }
                ],
                total=1,
            )

        @tool
        def list_retention_indicators(limit: int = 20) -> str:
            """List saved student retention indicators generated from attendance and academic records."""
            if limit < 1:
                limit = 1
            records = store.list_ai_retention_insights_for_org(
                org_id=org_id,
                limit=min(limit, 100),
            )
            return _tool_result(
                filters={"limit": limit},
                records=[
                    {
                        "student_id": item.student_id,
                        "student_name": item.student_name,
                        "risk_level": item.risk_level,
                        "heuristic_score": item.heuristic_score,
                        "evidence": item.evidence,
                        "recommendation": item.recommendation,
                    }
                    for item in records
                ],
                total=len(records),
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

        @tool("search_students_with_outstanding_fees", args_schema=OutstandingFeeSearchArgs)
        def search_students_with_outstanding_fees(limit: int = 20) -> str:
            """List students who have one or more unpaid or partially paid fee balances."""
            balances: dict[str, dict[str, object]] = {}
            for fee in store.list_fees(org_id=org_id):
                if fee.outstanding_amount <= 0:
                    continue
                student = store.get_student_public_for_org(
                    student_id=fee.student_id,
                    org_id=org_id,
                )
                current = balances.setdefault(
                    student.id,
                    {
                        "student_id": student.id,
                        "student_name": student.student_name,
                        "grade": student.grade,
                        "outstanding_amount": 0.0,
                        "fee_count": 0,
                    },
                )
                current["outstanding_amount"] = round(
                    float(current["outstanding_amount"]) + fee.outstanding_amount,
                    2,
                )
                current["fee_count"] = int(current["fee_count"]) + 1

            results = sorted(
                balances.values(),
                key=lambda record: (
                    -float(record["outstanding_amount"]),
                    str(record["student_name"]),
                ),
            )
            records = results[:limit]
            return _tool_result(
                filters={"limit": limit},
                records=records,
                total=len(results),
            )

        @tool("process_due_reminders", args_schema=MaintenanceActionArgs)
        def process_due_reminders(confirm: bool = True, limit: int = 500) -> str:
            """Process due fee and trial reminders for the authenticated organization."""
            if not confirm:
                return json.dumps(
                    {
                        "status": "confirmation_required",
                        "message": "Set confirm=true to process due reminders.",
                        "filters": {"organization_id": org_id},
                        "records": [],
                        "total": 0,
                    }
                )
            from app.services.maintenance import process_due_reminders as process

            result = process(limit=limit, org_id=org_id)
            return json.dumps(
                {
                    "status": "ok",
                    "filters": {"organization_id": org_id, "limit": limit},
                    "records": [{"action": "due_reminders", **result}],
                    "total": sum(result.values()),
                }
            )

        @tool("generate_low_attendance_alerts", args_schema=MaintenanceActionArgs)
        def generate_low_attendance_alerts(
            confirm: bool = True,
            limit: int = 500,
        ) -> str:
            """Generate low-attendance notifications for the authenticated organization."""
            if not confirm:
                return json.dumps(
                    {
                        "status": "confirmation_required",
                        "message": "Set confirm=true to generate low-attendance alerts.",
                        "filters": {"organization_id": org_id},
                        "records": [],
                        "total": 0,
                    }
                )
            from app.services.maintenance import run_low_attendance_checks

            created = run_low_attendance_checks(org_id=org_id)
            return json.dumps(
                {
                    "status": "ok",
                    "filters": {"organization_id": org_id},
                    "records": [{"action": "low_attendance_alerts", "created": created}],
                    "total": created,
                }
            )

        @tool("generate_weekly_summaries", args_schema=MaintenanceActionArgs)
        def generate_weekly_summaries(
            confirm: bool = True,
            limit: int = 500,
        ) -> str:
            """Generate weekly institute summary notifications for the authenticated organization."""
            if not confirm:
                return json.dumps(
                    {
                        "status": "confirmation_required",
                        "message": "Set confirm=true to generate weekly summaries.",
                        "filters": {"organization_id": org_id},
                        "records": [],
                        "total": 0,
                    }
                )
            from app.services.maintenance import run_weekly_summaries

            created = run_weekly_summaries(org_id=org_id)
            return json.dumps(
                {
                    "status": "ok",
                    "filters": {"organization_id": org_id},
                    "records": [{"action": "weekly_summaries", "created": created}],
                    "total": created,
                }
            )

        return [
            search_leads,
            search_students,
            search_trials,
            search_batches,
            get_batch_students,
            get_lead_pipeline_counts,
            get_dashboard_metrics,
            get_student_fees,
            get_student_attendance,
            search_students_by_attendance,
            get_student_performance,
            get_lead_score,
            list_retention_indicators,
            get_organization_fee_summary,
            search_students_with_outstanding_fees,
            process_due_reminders,
            generate_low_attendance_alerts,
            generate_weekly_summaries,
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
