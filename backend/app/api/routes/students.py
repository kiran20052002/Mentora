from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_organization
from app.repositories.store import store
from app.schemas.organization import OrganizationRecord
from app.schemas.student import StudentLifecycleStatus, StudentPublic

router = APIRouter(prefix="/students", tags=["students"])


@router.get("", response_model=list[StudentPublic])
async def list_students(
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
async def get_student(
    student_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> StudentPublic:
    """Get a single student by ID (organization-scoped)."""
    return store.get_student_public_for_org(
        student_id=student_id, org_id=current_org.id
    )
