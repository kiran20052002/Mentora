from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.auth import UserRecord
from app.schemas.organization import OrganizationRecord
from app.schemas.trial import (
    TrialCreateRequest,
    TrialOutcomeRequest,
    TrialPublic,
    TrialStatus,
    TrialUpdateRequest,
)

router = APIRouter(prefix="/trials", tags=["trials"])


@router.get("", response_model=list[TrialPublic])
async def list_trials(
    status_filter: TrialStatus | None = Query(default=None, alias="status"),
    lead_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[TrialPublic]:
    """List scheduled and completed trial classes for the current organization."""
    return store.list_trials(
        org_id=current_org.id,
        status_filter=status_filter,
        lead_id=lead_id,
        search=search,
    )


@router.post("", response_model=TrialPublic, status_code=status.HTTP_201_CREATED)
async def schedule_trial(
    payload: TrialCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TrialPublic:
    """Schedule a trial class for a lead, validating scheduling conflicts."""
    return store.create_trial(
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )


@router.get("/{trial_id}", response_model=TrialPublic)
async def get_trial(
    trial_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TrialPublic:
    """Get a single trial class by ID (organization-scoped)."""
    return store.get_trial_public_for_org(trial_id=trial_id, org_id=current_org.id)


@router.patch("/{trial_id}", response_model=TrialPublic)
async def update_trial(
    trial_id: str,
    payload: TrialUpdateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TrialPublic:
    """Update, reschedule, or change status of a trial class."""
    return store.update_trial(
        trial_id=trial_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )


@router.post("/{trial_id}/outcome", response_model=TrialPublic)
async def record_trial_outcome(
    trial_id: str,
    payload: TrialOutcomeRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TrialPublic:
    """Record attendance, tutor/parent feedback, outcome, and follow-up date."""
    return store.record_trial_outcome(
        trial_id=trial_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )
