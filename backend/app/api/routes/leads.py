from typing import Literal

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.activity import ActivityCreateRequest, ActivityPublic
from app.schemas.auth import UserRecord
from app.schemas.lead import (
    LeadCreateRequest,
    LeadPublic,
    LeadSource,
    LeadStage,
    LeadStageTransitionRequest,
    LeadUpdateRequest,
    PaginatedLeadsResponse,
)
from app.schemas.organization import OrganizationRecord
from app.schemas.student import ConvertLeadRequest, StudentPublic

router = APIRouter(prefix="/leads", tags=["leads"])


@router.get("", response_model=PaginatedLeadsResponse)
def list_leads(
    search: str | None = Query(default=None),
    stage: LeadStage | None = Query(default=None),
    source: LeadSource | None = Query(default=None),
    contact_id: str | None = Query(default=None),
    sort: Literal["newest", "oldest", "updated", "name"] = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> PaginatedLeadsResponse:
    """List leads for the current organization with search, filters, and pagination."""
    items, total, total_pages = store.list_leads(
        org_id=current_org.id,
        search=search,
        stage=stage,
        source=source,
        contact_id=contact_id,
        sort=sort,
        page=page,
        limit=limit,
    )
    return PaginatedLeadsResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
        stage_counts=store.lead_stage_counts(
            org_id=current_org.id,
            search=search,
            source=source,
            contact_id=contact_id,
        ),
    )


@router.post("", response_model=LeadPublic, status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadPublic:
    """Create a new student lead associated with a parent contact."""
    return store.create_lead(
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )


@router.get("/{lead_id}", response_model=LeadPublic)
def get_lead(
    lead_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadPublic:
    """Get lead details by ID (organization-scoped)."""
    return store.get_lead_public_for_org(lead_id=lead_id, org_id=current_org.id)


@router.patch("/{lead_id}", response_model=LeadPublic)
def update_lead(
    lead_id: str,
    payload: LeadUpdateRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadPublic:
    """Update lead attributes (organization-scoped)."""
    return store.update_lead(
        lead_id=lead_id,
        org_id=current_org.id,
        payload=payload,
    )


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(
    lead_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> None:
    """Delete a lead (organization-scoped)."""
    store.delete_lead(lead_id=lead_id, org_id=current_org.id)


@router.patch("/{lead_id}/stage", response_model=LeadPublic)
def transition_lead_stage(
    lead_id: str,
    payload: LeadStageTransitionRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadPublic:
    """Validate and apply an admission pipeline stage transition."""
    return store.transition_lead_stage(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )


@router.get("/{lead_id}/activities", response_model=list[ActivityPublic])
def list_lead_activities(
    lead_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[ActivityPublic]:
    """List chronological activities for a lead."""
    records = store.list_lead_activities(lead_id=lead_id, org_id=current_org.id)
    return [ActivityPublic.model_validate(item) for item in records]


@router.post(
    "/{lead_id}/activities",
    response_model=ActivityPublic,
    status_code=status.HTTP_201_CREATED,
)
def create_lead_activity(
    lead_id: str,
    payload: ActivityCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> ActivityPublic:
    """Log an activity on a lead."""
    record = store.create_lead_activity(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )
    return ActivityPublic.model_validate(record)


@router.post(
    "/{lead_id}/convert",
    response_model=StudentPublic,
    status_code=status.HTTP_201_CREATED,
)
def convert_lead_to_student(
    lead_id: str,
    payload: ConvertLeadRequest | None = None,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> StudentPublic:
    """Convert a qualified/trial lead into an Active enrolled student."""
    return store.convert_lead_to_student(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )
