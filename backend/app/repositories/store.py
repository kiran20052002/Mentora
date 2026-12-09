from datetime import datetime, timezone
import re
import uuid

from app.core.exceptions import ConflictError
from app.schemas.auth import UserRecord
from app.schemas.organization import OrganizationRecord, OrganizationSettings


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "organization"


class InMemoryStore:
    """In-memory repository for users, organizations, and revoked token IDs."""

    def __init__(self) -> None:
        self._users_by_id: dict[str, UserRecord] = {}
        self._user_ids_by_email: dict[str, str] = {}
        self._orgs_by_id: dict[str, OrganizationRecord] = {}
        self._revoked_jtis: set[str] = set()

    def reset(self) -> None:
        """Clear all stored records (used for test isolation)."""
        self._users_by_id.clear()
        self._user_ids_by_email.clear()
        self._orgs_by_id.clear()
        self._revoked_jtis.clear()

    def get_user_by_email(self, email: str) -> UserRecord | None:
        user_id = self._user_ids_by_email.get(email.strip().lower())
        if user_id is None:
            return None
        return self._users_by_id.get(user_id)

    def get_user_by_id(self, user_id: str) -> UserRecord | None:
        return self._users_by_id.get(user_id)

    def get_organization_by_id(self, org_id: str) -> OrganizationRecord | None:
        return self._orgs_by_id.get(org_id)

    def create_user_with_organization(
        self,
        *,
        name: str,
        email: str,
        hashed_password: str,
        organization_name: str | None = None,
    ) -> tuple[UserRecord, OrganizationRecord]:
        normalized_email = email.strip().lower()
        if normalized_email in self._user_ids_by_email:
            raise ConflictError("An account with this email already exists.")

        now = datetime.now(timezone.utc)
        user_id = str(uuid.uuid4())
        org_id = str(uuid.uuid4())
        resolved_org_name = organization_name or f"{name}'s Institute"
        base_slug = _slugify(resolved_org_name)
        slug = f"{base_slug}-{org_id[:6]}"

        org = OrganizationRecord(
            id=org_id,
            name=resolved_org_name,
            slug=slug,
            owner_id=user_id,
            settings=OrganizationSettings(contact_email=normalized_email),
            created_at=now,
            updated_at=now,
        )
        user = UserRecord(
            id=user_id,
            name=name,
            email=normalized_email,
            hashed_password=hashed_password,
            organization_id=org_id,
            role="owner",
            is_active=True,
            created_at=now,
        )

        self._orgs_by_id[org_id] = org
        self._users_by_id[user_id] = user
        self._user_ids_by_email[normalized_email] = user_id
        return user, org

    def update_organization(self, org: OrganizationRecord) -> OrganizationRecord:
        org.updated_at = datetime.now(timezone.utc)
        self._orgs_by_id[org.id] = org
        return org

    def revoke_token_jti(self, jti: str) -> None:
        self._revoked_jtis.add(jti)

    def is_token_revoked(self, jti: str) -> bool:
        return jti in self._revoked_jtis


store = InMemoryStore()
