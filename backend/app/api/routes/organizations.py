from fastapi import APIRouter, Depends

from app.api.deps import (
    get_current_organization,
    get_scoped_organization,
    require_owner,
)
from app.repositories.store import store
from app.schemas.auth import UserRecord
from app.schemas.organization import (
    OrganizationPublic,
    OrganizationRecord,
    OrganizationSettingsUpdateRequest,
)

router = APIRouter(prefix="/organizations", tags=["organizations"])


def _apply_settings_update(
    org: OrganizationRecord, payload: OrganizationSettingsUpdateRequest
) -> OrganizationRecord:
    if payload.name is not None:
        org.name = payload.name

    settings_updates = payload.model_dump(
        exclude={"name"},
        exclude_unset=True,
    )
    if settings_updates:
        org.settings = org.settings.model_copy(update=settings_updates)

    return store.update_organization(org)


@router.get("/current", response_model=OrganizationPublic)
async def get_current_org(
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> OrganizationPublic:
    """Get the authenticated user's organization."""
    return OrganizationPublic.model_validate(current_org)


@router.patch("/current/settings", response_model=OrganizationPublic)
async def update_current_org_settings(
    payload: OrganizationSettingsUpdateRequest,
    _owner: UserRecord = Depends(require_owner),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> OrganizationPublic:
    """Update the authenticated user's organization name and settings."""
    updated = _apply_settings_update(current_org, payload)
    return OrganizationPublic.model_validate(updated)


@router.get("/{org_id}", response_model=OrganizationPublic)
async def get_org_by_id(
    org: OrganizationRecord = Depends(get_scoped_organization),
) -> OrganizationPublic:
    """Get an organization by ID (only allowed for the user's own organization)."""
    return OrganizationPublic.model_validate(org)


@router.patch("/{org_id}/settings", response_model=OrganizationPublic)
async def update_org_settings_by_id(
    payload: OrganizationSettingsUpdateRequest,
    _owner: UserRecord = Depends(require_owner),
    org: OrganizationRecord = Depends(get_scoped_organization),
) -> OrganizationPublic:
    """Update an organization's settings by ID (owner + same organization only)."""
    updated = _apply_settings_update(org, payload)
    return OrganizationPublic.model_validate(updated)
