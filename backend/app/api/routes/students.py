from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.auth import UserRecord
from app.schemas.organization import OrganizationRecord
from app.schemas.student import (
    StudentLifecycleStatus,
    StudentPublic,
    StudentUpdateRequest,
)

router = APIRouter(prefix="/students", tags=["students"])


@router.get("", response_model=list[StudentPublic])
def list_students(
    lifecycle_status: StudentLifecycleStatus | None = Query(default=None),
    search: str | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[StudentPublic]:
    """List enrolled students for the current organization."""
    return store.list_students(
        org_id=current_org.id,
        lifecycle_status=lifecycle_status,
        search=search,
    )


@router.get("/{student_id}", response_model=StudentPublic)
def get_student(
    student_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> StudentPublic:
    """Get a single student by ID (organization-scoped)."""
    return store.get_student_public_for_org(
        student_id=student_id, org_id=current_org.id
    )


@router.patch("/{student_id}", response_model=StudentPublic)
def update_student(
    student_id: str,
    payload: StudentUpdateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> StudentPublic:
    """Update a student's lifecycle status (Active, Paused, ...) or notes."""
    return store.update_student(
        student_id=student_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )
