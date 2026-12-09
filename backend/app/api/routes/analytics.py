import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.api.deps import get_current_organization
from app.core.exceptions import BadRequestError
from app.repositories.store import store
from app.schemas.analytics import AnalyticsReport, AnalyticsReportType, DashboardAnalytics
from app.schemas.lead import LeadSource
from app.schemas.organization import OrganizationRecord

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _validate_date_range(from_date: date | None, to_date: date | None) -> None:
    if from_date and to_date and from_date > to_date:
        raise BadRequestError("from_date cannot be after to_date.")


@router.get("/dashboard", response_model=DashboardAnalytics)
async def dashboard_analytics(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> DashboardAnalytics:
    _validate_date_range(from_date, to_date)
    return store.get_dashboard_analytics(
        org_id=current_org.id,
        from_date=from_date,
        to_date=to_date,
    )


@router.get("/reports/{report_type}", response_model=AnalyticsReport)
async def analytics_report(
    report_type: AnalyticsReportType,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    batch_id: str | None = Query(default=None),
    subject: str | None = Query(default=None, max_length=100),
    lead_source: LeadSource | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AnalyticsReport:
    _validate_date_range(from_date, to_date)
    return store.get_analytics_report(
        org_id=current_org.id,
        report_type=report_type,
        from_date=from_date,
        to_date=to_date,
        batch_id=batch_id,
        subject=subject.strip() if subject and subject.strip() else None,
        lead_source=lead_source,
    )


@router.get("/reports/{report_type}/csv")
async def export_analytics_report(
    report_type: AnalyticsReportType,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    batch_id: str | None = Query(default=None),
    subject: str | None = Query(default=None, max_length=100),
    lead_source: LeadSource | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> Response:
    _validate_date_range(from_date, to_date)
    report = store.get_analytics_report(
        org_id=current_org.id,
        report_type=report_type,
        from_date=from_date,
        to_date=to_date,
        batch_id=batch_id,
        subject=subject.strip() if subject and subject.strip() else None,
        lead_source=lead_source,
    )
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=report.columns, extrasaction="ignore")
    writer.writeheader()
    for row in report.rows:
        safe_row = {
            key: _safe_csv_value(row.get(key, ""))
            for key in report.columns
        }
        writer.writerow(safe_row)
    suffix = f"-{from_date.isoformat()}-to-{to_date.isoformat()}" if from_date and to_date else ""
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{report_type}{suffix}.csv"'
        },
    )


def _safe_csv_value(value: object) -> object:
    if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value
