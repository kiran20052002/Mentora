from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.activity import ActivityCreateRequest, ActivityPublic
from app.schemas.auth import UserRecord
from app.schemas.contact import (
    ContactCreateRequest,
    ContactPublic,
    ContactUpdateRequest,
    PaginatedContactsResponse,
)
from app.schemas.organization import OrganizationRecord

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=PaginatedContactsResponse)
async def list_contacts(
    search: str | None = Query(default=None),
    archived: bool | None = Query(default=False),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> PaginatedContactsResponse:
    """List parent contacts for the current organization with search and pagination."""
    items, total, total_pages = store.list_contacts(
        org_id=current_org.id,
        search=search,
        archived=archived,
        page=page,
        limit=limit,
    )
    return PaginatedContactsResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.post("", response_model=ContactPublic, status_code=status.HTTP_201_CREATED)
async def create_contact(
    payload: ContactCreateRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> ContactPublic:
    """Create a parent contact scoped to the current organization."""
    return store.create_contact(org_id=current_org.id, payload=payload)


@router.get("/{contact_id}", response_model=ContactPublic)
async def get_contact(
    contact_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> ContactPublic:
    """Get a single parent contact by ID (organization-scoped)."""
    return store.get_contact_public_for_org(
        contact_id=contact_id, org_id=current_org.id
    )


@router.patch("/{contact_id}", response_model=ContactPublic)
async def update_contact(
    contact_id: str,
    payload: ContactUpdateRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> ContactPublic:
    """Update or archive a parent contact (organization-scoped)."""
    return store.update_contact(
        contact_id=contact_id, org_id=current_org.id, payload=payload
    )


@router.get("/{contact_id}/activities", response_model=list[ActivityPublic])
async def list_contact_activities(
    contact_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[ActivityPublic]:
    """List chronological activities for a contact and its associated leads."""
    records = store.list_contact_activities(
        contact_id=contact_id, org_id=current_org.id
    )
    return [ActivityPublic.model_validate(item) for item in records]


@router.post(
    "/{contact_id}/activities",
    response_model=ActivityPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_contact_activity(
    contact_id: str,
    payload: ActivityCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> ActivityPublic:
    """Log an activity on a parent contact."""
    record = store.create_contact_activity(
        contact_id=contact_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )
    return ActivityPublic.model_validate(record)
