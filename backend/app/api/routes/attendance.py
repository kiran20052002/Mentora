from datetime import date
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.attendance import (
    AttendanceEntryCreateRequest,
    AttendanceEntryPublic,
    AttendanceEntryUpdateRequest,
    AttendanceSessionCreateRequest,
    AttendanceSessionPublic,
    AttendanceSummary,
    AttendanceStatus,
)
from app.schemas.auth import UserRecord
from app.schemas.organization import OrganizationRecord

router = APIRouter(prefix="/attendance", tags=["attendance"])


@router.get("/sessions", response_model=list[AttendanceSessionPublic])
async def list_sessions(
    batch_id: str | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[AttendanceSessionPublic]:
    return store.list_attendance_sessions(
        org_id=current_org.id, batch_id=batch_id, from_date=from_date, to_date=to_date
    )


@router.post(
    "/sessions",
    response_model=AttendanceSessionPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_session(
    payload: AttendanceSessionCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AttendanceSessionPublic:
    return store.create_attendance_session(
        org_id=current_org.id, user=current_user, payload=payload
    )


@router.get("/sessions/{session_id}", response_model=AttendanceSessionPublic)
async def get_session(
    session_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AttendanceSessionPublic:
    return store.get_attendance_session(session_id=session_id, org_id=current_org.id)


@router.get("/sessions/{session_id}/records", response_model=list[AttendanceEntryPublic])
async def list_session_records(
    session_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[AttendanceEntryPublic]:
    return store.list_attendance_session_entries(
        session_id=session_id, org_id=current_org.id
    )


@router.post(
    "/sessions/{session_id}/records",
    response_model=AttendanceEntryPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_record(
    session_id: str,
    payload: AttendanceEntryCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AttendanceEntryPublic:
    return store.create_attendance_entry(
        session_id=session_id, org_id=current_org.id, user=current_user, payload=payload
    )


@router.patch(
    "/sessions/{session_id}/records/{student_id}",
    response_model=AttendanceEntryPublic,
)
async def update_record(
    session_id: str,
    student_id: str,
    payload: AttendanceEntryUpdateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AttendanceEntryPublic:
    return store.update_attendance_entry(
        session_id=session_id, student_id=student_id, org_id=current_org.id,
        user=current_user, payload=payload,
    )


@router.get("/history", response_model=list[AttendanceEntryPublic])
async def attendance_history(
    batch_id: str | None = Query(default=None),
    student_id: str | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    status_filter: AttendanceStatus | None = Query(default=None, alias="status"),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[AttendanceEntryPublic]:
    return store.list_attendance_entries(
        org_id=current_org.id, batch_id=batch_id, student_id=student_id,
        from_date=from_date, to_date=to_date, status_filter=status_filter,
    )


@router.get("/summary", response_model=AttendanceSummary)
async def attendance_summary(
    batch_id: str | None = Query(default=None),
    student_id: str | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AttendanceSummary:
    return store.attendance_summary(
        org_id=current_org.id, batch_id=batch_id, student_id=student_id,
        from_date=from_date, to_date=to_date,
    )