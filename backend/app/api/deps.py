from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import AuthenticationError, AuthorizationError, NotFoundError
from app.core.security import decode_access_token
from app.repositories.store import store
from app.schemas.auth import UserRecord
from app.schemas.organization import OrganizationRecord

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """Validate Bearer JWT and return its decoded payload."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing or invalid authentication credentials.")

    payload = decode_access_token(credentials.credentials)
    if store.is_token_revoked(payload["jti"]):
        raise AuthenticationError("Authentication token has been revoked.")

    return payload


def get_current_user(
    payload: dict = Depends(get_current_token_payload),
) -> UserRecord:
    """Resolve and return the authenticated active user."""
    user = store.get_user_by_id(payload["sub"])
    if user is None or not user.is_active:
        raise AuthenticationError("User account is invalid or inactive.")
    if user.organization_id != payload.get("org_id"):
        raise AuthenticationError("Token organization scope is invalid.")
    return user


def get_current_organization(
    current_user: UserRecord = Depends(get_current_user),
) -> OrganizationRecord:
    """Return the organization belonging to the current authenticated user."""
    org = store.get_organization_by_id(current_user.organization_id)
    if org is None:
        raise AuthorizationError("User is not associated with an active organization.")
    return org


def require_owner(
    current_user: UserRecord = Depends(get_current_user),
) -> UserRecord:
    """Require the current user to hold the organization owner role."""
    if current_user.role != "owner":
        raise AuthorizationError("Only the organization owner can perform this action.")
    return current_user


def get_scoped_organization(
    org_id: str,
    current_user: UserRecord = Depends(get_current_user),
) -> OrganizationRecord:
    """Enforce organization-level isolation for explicit organization ID routes."""
    if current_user.organization_id != org_id:
        raise AuthorizationError("You do not have access to this organization.")
    org = store.get_organization_by_id(org_id)
    if org is None:
        raise NotFoundError("Organization not found.")
    return org
