from fastapi import APIRouter, Depends, status

from app.api.deps import (
    get_current_organization,
    get_current_token_payload,
    get_current_user,
)
from app.core.exceptions import AuthenticationError
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.store import store
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    RegisterRequest,
    UserPublic,
    UserRecord,
)
from app.schemas.organization import OrganizationPublic, OrganizationRecord

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def register(payload: RegisterRequest) -> AuthResponse:
    """Register a new user, onboard their organization as owner, and issue a JWT."""
    hashed = hash_password(payload.password)
    user, org = store.create_user_with_organization(
        name=payload.name,
        email=payload.email,
        hashed_password=hashed,
        organization_name=payload.organization_name,
    )
    token = create_access_token(
        subject=user.id,
        organization_id=org.id,
        role=user.role,
    )
    return AuthResponse(
        access_token=token,
        user=UserPublic.model_validate(user),
        organization=OrganizationPublic.model_validate(org),
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def login(payload: LoginRequest) -> AuthResponse:
    """Authenticate an existing user and issue a JWT."""
    user = store.get_user_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AuthenticationError("Invalid email or password.")
    if not user.is_active:
        raise AuthenticationError("User account is inactive.")

    org = store.get_organization_by_id(user.organization_id)
    if org is None:
        raise AuthenticationError("Organization for user was not found.")

    token = create_access_token(
        subject=user.id,
        organization_id=org.id,
        role=user.role,
    )
    return AuthResponse(
        access_token=token,
        user=UserPublic.model_validate(user),
        organization=OrganizationPublic.model_validate(org),
    )


@router.post("/logout")
async def logout(payload: dict = Depends(get_current_token_payload)) -> dict[str, str]:
    """Revoke the current JWT access token."""
    store.revoke_token_jti(payload["jti"])
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=MeResponse)
async def me(
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> MeResponse:
    """Return the currently authenticated user and their organization."""
    return MeResponse(
        user=UserPublic.model_validate(current_user),
        organization=OrganizationPublic.model_validate(current_org),
    )
