from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_organization
from app.repositories.store import store
from app.schemas.batch import (
    BatchCreateRequest,
    BatchPublic,
    BatchStudentAssignmentRequest,
    BatchUpdateRequest,
)
from app.schemas.organization import OrganizationRecord
from app.schemas.student import StudentPublic

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("", response_model=list[BatchPublic])
async def list_batches(
    search: str | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[BatchPublic]:
    return store.list_batches(org_id=current_org.id, search=search)


@router.post("", response_model=BatchPublic, status_code=status.HTTP_201_CREATED)
async def create_batch(
    payload: BatchCreateRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> BatchPublic:
    return store.create_batch(org_id=current_org.id, payload=payload)


@router.get("/{batch_id}", response_model=BatchPublic)
async def get_batch(
    batch_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> BatchPublic:
    return store.get_batch_public_for_org(batch_id=batch_id, org_id=current_org.id)


@router.patch("/{batch_id}", response_model=BatchPublic)
async def update_batch(
    batch_id: str,
    payload: BatchUpdateRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> BatchPublic:
    return store.update_batch(batch_id=batch_id, org_id=current_org.id, payload=payload)


@router.delete("/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_batch(
    batch_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> Response:
    store.delete_batch(batch_id=batch_id, org_id=current_org.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{batch_id}/students", response_model=list[StudentPublic])
async def list_batch_students(
    batch_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[StudentPublic]:
    return store.list_batch_students(batch_id=batch_id, org_id=current_org.id)


@router.post("/{batch_id}/students", response_model=BatchPublic)
async def assign_student(
    batch_id: str,
    payload: BatchStudentAssignmentRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> BatchPublic:
    return store.assign_student_to_batch(
        batch_id=batch_id, student_id=payload.student_id, org_id=current_org.id
    )


@router.delete("/{batch_id}/students/{student_id}", response_model=BatchPublic)
async def remove_student(
    batch_id: str,
    student_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> BatchPublic:
    return store.remove_student_from_batch(
        batch_id=batch_id, student_id=student_id, org_id=current_org.id
    )