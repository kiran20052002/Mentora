from datetime import date, datetime, timedelta, timezone
import math
import re
import threading
from typing import Any
import uuid
from zoneinfo import ZoneInfo

from app.core.exceptions import (
    AuthorizationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.schemas.activity import ActivityCreateRequest, ActivityRecord
from app.schemas.activity import ActivityPublic
from app.schemas.ai import (
    AIDraftRecord,
    AIUsageRecord,
    AgentMessageRecord,
    AgentSessionRecord,
    LeadScoreRecord,
    RetentionInsightRecord,
)
from app.schemas.analytics import (
    AnalyticsReport,
    AnalyticsReportType,
    AttendanceOverview,
    DashboardAnalytics,
    UpcomingTrial,
)
from app.schemas.academic import (
    PerformancePoint,
    StudentPerformance,
    TestCreateRequest,
    TestPublic,
    TestRecord,
    TestResultCreateRequest,
    TestResultPublic,
    TestResultRecord,
    TestResultUpdateRequest,
    TestUpdateRequest,
)
from app.schemas.attendance import (
    AttendanceEntryCreateRequest,
    AttendanceEntryPublic,
    AttendanceEntryRecord,
    AttendanceEntryUpdateRequest,
    AttendanceSessionCreateRequest,
    AttendanceSessionPublic,
    AttendanceSessionRecord,
    AttendanceSummary,
)
from app.schemas.auth import UserRecord
from app.schemas.batch import (
    BatchCreateRequest,
    BatchPublic,
    BatchRecord,
    BatchUpdateRequest,
)
from app.schemas.contact import (
    ContactCreateRequest,
    ContactPublic,
    ContactRecord,
    ContactUpdateRequest,
)
from app.schemas.fee import (
    FeeCreateRequest,
    FeePublic,
    FeeRecord,
    FeeStatus,
    FeeSummary,
    InstallmentPublic,
    PaymentCreateRequest,
    PaymentPublic,
    PaymentRecord,
    PaymentReversalRequest,
)
from app.schemas.lead import (
    ALLOWED_STAGE_TRANSITIONS,
    LeadSource,
    LeadCreateRequest,
    LeadPublic,
    LeadRecord,
    LeadStageTransitionRequest,
    LeadUpdateRequest,
    VALID_LEAD_STAGES,
)
from app.schemas.organization import OrganizationRecord, OrganizationSettings
from app.schemas.notifications import EmailDeliveryRecord, NotificationRecord, ReminderRecord
from app.schemas.student import (
    ConvertLeadRequest,
    StudentPublic,
    StudentRecord,
    StudentUpdateRequest,
)
from app.schemas.trial import (
    TrialCreateRequest,
    TrialOutcomeRequest,
    TrialPublic,
    TrialRecord,
    TrialUpdateRequest,
)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "organization"


def _paginate(items: list, page: int, limit: int) -> tuple[list, int, int]:
    total = len(items)
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    start = (page - 1) * limit
    end = start + limit
    return items[start:end], total, total_pages


class InMemoryStore:
    """In-memory repository for users, organizations, contacts, leads, and activities."""

    def __init__(self) -> None:
        self._users_by_id: dict[str, UserRecord] = {}
        self._user_ids_by_email: dict[str, str] = {}
        self._orgs_by_id: dict[str, OrganizationRecord] = {}
        self._revoked_jtis: set[str] = set()
        self._contacts_by_id: dict[str, ContactRecord] = {}
        self._leads_by_id: dict[str, LeadRecord] = {}
        self._activities_by_id: dict[str, ActivityRecord] = {}
        self._trials_by_id: dict[str, TrialRecord] = {}
        self._students_by_id: dict[str, StudentRecord] = {}
        self._student_ids_by_lead_id: dict[str, str] = {}
        self._batches_by_id: dict[str, BatchRecord] = {}
        self._batch_student_ids: dict[str, set[str]] = {}
        self._attendance_sessions_by_id: dict[str, AttendanceSessionRecord] = {}
        self._attendance_entries_by_id: dict[str, AttendanceEntryRecord] = {}
        self._attendance_entry_ids_by_session_student: dict[tuple[str, str], str] = {}
        self._tests_by_id: dict[str, TestRecord] = {}
        self._test_results_by_id: dict[str, TestResultRecord] = {}
        self._test_result_ids_by_test_student: dict[tuple[str, str], str] = {}
        self._fees_by_id: dict[str, FeeRecord] = {}
        self._payments_by_id: dict[str, PaymentRecord] = {}
        self._fee_lock = threading.RLock()
        self._notifications_by_id: dict[str, NotificationRecord] = {}
        self._reminders_by_id: dict[str, ReminderRecord] = {}
        self._email_deliveries_by_id: dict[str, EmailDeliveryRecord] = {}
        self._notification_lock = threading.RLock()
        self._ai_scores_by_id: dict[str, LeadScoreRecord] = {}
        self._ai_drafts_by_id: dict[str, AIDraftRecord] = {}
        self._ai_retention_insights_by_id: dict[str, RetentionInsightRecord] = {}
        self._ai_usage_by_id: dict[str, AIUsageRecord] = {}
        self._ai_lock = threading.RLock()
        self._agent_sessions_by_id: dict[str, AgentSessionRecord] = {}
        self._agent_messages_by_id: dict[str, AgentMessageRecord] = {}

    @staticmethod
    def _where(records: Any, **filters: Any) -> list[Any]:
        """Return records whose fields equal every given filter value.

        Mongo-backed maps answer this with an indexed query instead of
        loading every organization's documents into memory.
        """
        find_where = getattr(records, "find_where", None)
        if find_where is not None:
            return find_where(filters)
        return [
            record
            for record in records.values()
            if all(getattr(record, field) == value for field, value in filters.items())
        ]

    def reset(self) -> None:
        """Clear all stored records (used for test isolation)."""
        self._users_by_id.clear()
        self._user_ids_by_email.clear()
        self._orgs_by_id.clear()
        self._revoked_jtis.clear()
        self._contacts_by_id.clear()
        self._leads_by_id.clear()
        self._activities_by_id.clear()
        self._trials_by_id.clear()
        self._students_by_id.clear()
        self._student_ids_by_lead_id.clear()
        self._batches_by_id.clear()
        self._batch_student_ids.clear()
        self._attendance_sessions_by_id.clear()
        self._attendance_entries_by_id.clear()
        self._attendance_entry_ids_by_session_student.clear()
        self._tests_by_id.clear()
        self._test_results_by_id.clear()
        self._test_result_ids_by_test_student.clear()
        self._fees_by_id.clear()
        self._payments_by_id.clear()
        self._notifications_by_id.clear()
        self._reminders_by_id.clear()
        self._email_deliveries_by_id.clear()
        self._ai_scores_by_id.clear()
        self._ai_drafts_by_id.clear()
        self._ai_retention_insights_by_id.clear()
        self._ai_usage_by_id.clear()
        self._agent_sessions_by_id.clear()
        self._agent_messages_by_id.clear()

    def create_notification(self, record: NotificationRecord) -> NotificationRecord:
        with self._notification_lock:
            if record.dedupe_key:
                existing = next(
                    (
                        item
                        for item in self._notifications_by_id.values()
                        if item.organization_id == record.organization_id
                        and item.user_id == record.user_id
                        and item.dedupe_key == record.dedupe_key
                    ),
                    None,
                )
                if existing is not None:
                    return existing
            return self._notifications_by_id.setdefault(record.id, record)

    def list_notifications(
        self, *, org_id: str, user_id: str, unread_only: bool = False
    ) -> list[NotificationRecord]:
        records = [
            item
            for item in self._notifications_by_id.values()
            if item.organization_id == org_id
            and item.user_id == user_id
            and (not unread_only or not item.is_read)
        ]
        return sorted(records, key=lambda item: item.created_at, reverse=True)

    def unread_notification_count(self, *, org_id: str, user_id: str) -> int:
        return sum(
            1
            for item in self._notifications_by_id.values()
            if item.organization_id == org_id
            and item.user_id == user_id
            and not item.is_read
        )

    def mark_notification_read(
        self, *, notification_id: str, org_id: str, user_id: str
    ) -> NotificationRecord:
        with self._notification_lock:
            record = self._notifications_by_id.get(notification_id)
            if record is None or record.organization_id != org_id or record.user_id != user_id:
                raise NotFoundError("Notification not found.")
            if not record.is_read:
                record = record.model_copy(
                    update={"is_read": True, "read_at": datetime.now(timezone.utc)}
                )
                self._notifications_by_id[notification_id] = record
            return record

    def mark_all_notifications_read(self, *, org_id: str, user_id: str) -> int:
        """Mark every unread notification of a user as read; return how many changed."""
        with self._notification_lock:
            now = datetime.now(timezone.utc)
            changed = 0
            for record in self.list_notifications(
                org_id=org_id, user_id=user_id, unread_only=True
            ):
                self._notifications_by_id[record.id] = record.model_copy(
                    update={"is_read": True, "read_at": now}
                )
                changed += 1
            return changed

    def save_reminder(self, record: ReminderRecord) -> ReminderRecord:
        with self._notification_lock:
            existing = next(
                (
                    item
                    for item in self._reminders_by_id.values()
                    if item.organization_id == record.organization_id
                    and item.idempotency_key == record.idempotency_key
                ),
                None,
            )
            if existing is not None:
                return existing
            self._reminders_by_id[record.id] = record
            return record

    def get_reminder(self, reminder_id: str) -> ReminderRecord | None:
        return self._reminders_by_id.get(reminder_id)

    def list_reminders(self, *, org_id: str, user_id: str) -> list[ReminderRecord]:
        return sorted(
            [
                item
                for item in self._reminders_by_id.values()
                if item.organization_id == org_id and item.user_id == user_id
            ],
            key=lambda item: item.scheduled_at,
            reverse=True,
        )

    def list_pending_reminders(
        self, *, now: datetime, limit: int = 500, org_id: str | None = None
    ) -> list[ReminderRecord]:
        records = [
            item
            for item in self._reminders_by_id.values()
            if (org_id is None or item.organization_id == org_id)
            and (
                (item.status == "pending" and item.scheduled_at <= now)
                or (
                    item.status == "sending"
                    and item.locked_until is not None
                    and item.locked_until <= now
                )
            )
        ]
        return sorted(records, key=lambda item: item.scheduled_at)[:limit]

    def claim_reminder(
        self, *, reminder_id: str, now: datetime, lease_seconds: int = 300
    ) -> ReminderRecord | None:
        with self._notification_lock:
            reminder = self._reminders_by_id.get(reminder_id)
            if reminder is None or reminder.status in {
                "sent", "skipped", "cancelled", "failed"
            }:
                return None
            if reminder.status == "sending" and reminder.locked_until and reminder.locked_until > now:
                return None
            claimed = reminder.model_copy(
                update={
                    "status": "sending",
                    "attempt_count": reminder.attempt_count + 1,
                    "locked_until": now + timedelta(seconds=lease_seconds),
                    "updated_at": now,
                }
            )
            self._reminders_by_id[reminder_id] = claimed
            return claimed

    def update_reminder(self, record: ReminderRecord) -> ReminderRecord:
        with self._notification_lock:
            self._reminders_by_id[record.id] = record
            return record

    def cancel_trial_followups(
        self, *, org_id: str, lead_id: str, except_key: str | None = None
    ) -> None:
        with self._notification_lock:
            for reminder in list(self._reminders_by_id.values()):
                if (
                    reminder.organization_id == org_id
                    and reminder.kind == "trial"
                    and reminder.status == "pending"
                    and reminder.trial_id
                    and reminder.idempotency_key != except_key
                ):
                    trial = self._trials_by_id.get(reminder.trial_id)
                    if trial and trial.lead_id == lead_id:
                        self._reminders_by_id[reminder.id] = reminder.model_copy(
                            update={
                                "status": "cancelled",
                                "updated_at": datetime.now(timezone.utc),
                            }
                        )

    def save_email_delivery(self, record: EmailDeliveryRecord) -> EmailDeliveryRecord:
        with self._notification_lock:
            existing = next(
                (
                    item
                    for item in self._email_deliveries_by_id.values()
                    if item.organization_id == record.organization_id
                    and item.idempotency_key == record.idempotency_key
                ),
                None,
            )
            if existing is not None:
                return existing
            self._email_deliveries_by_id[record.id] = record
            return record

    def get_email_delivery(
        self, *, org_id: str, idempotency_key: str
    ) -> EmailDeliveryRecord | None:
        return next(
            (
                item
                for item in self._email_deliveries_by_id.values()
                if item.organization_id == org_id
                and item.idempotency_key == idempotency_key
            ),
            None,
        )

    def update_email_delivery(self, record: EmailDeliveryRecord) -> EmailDeliveryRecord:
        with self._notification_lock:
            self._email_deliveries_by_id[record.id] = record
            return record

    def claim_email_delivery(
        self, *, org_id: str, idempotency_key: str
    ) -> EmailDeliveryRecord | None:
        with self._notification_lock:
            record = self.get_email_delivery(
                org_id=org_id, idempotency_key=idempotency_key
            )
            if record is None or record.status not in {"pending", "failed"}:
                return None
            claimed = record.model_copy(
                update={"status": "sending", "updated_at": datetime.now(timezone.utc)}
            )
            self._email_deliveries_by_id[claimed.id] = claimed
            return claimed

    # --- Users & Organizations ---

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

    # --- Contacts ---

    def _to_contact_public(self, contact: ContactRecord) -> ContactPublic:
        lead_count = sum(
            1
            for lead in self._where(
                self._leads_by_id,
                organization_id=contact.organization_id,
                contact_id=contact.id,
            )
            if lead.organization_id == contact.organization_id
            and lead.contact_id == contact.id
        )
        return ContactPublic(
            **contact.model_dump(),
            lead_count=lead_count,
        )

    def create_contact(
        self, *, org_id: str, payload: ContactCreateRequest
    ) -> ContactPublic:
        now = datetime.now(timezone.utc)
        contact = ContactRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            parent_name=payload.parent_name,
            email=payload.email,
            phone=payload.phone,
            notes=payload.notes,
            student_names=list(dict.fromkeys(payload.student_names)),
            is_archived=False,
            created_at=now,
            updated_at=now,
        )
        self._contacts_by_id[contact.id] = contact
        return self._to_contact_public(contact)

    def get_contact_for_org(self, *, contact_id: str, org_id: str) -> ContactRecord:
        contact = self._contacts_by_id.get(contact_id)
        if contact is None:
            raise NotFoundError("Contact not found.")
        if contact.organization_id != org_id:
            raise AuthorizationError("You do not have access to this contact.")
        return contact

    def get_contact_public_for_org(
        self, *, contact_id: str, org_id: str
    ) -> ContactPublic:
        contact = self.get_contact_for_org(contact_id=contact_id, org_id=org_id)
        return self._to_contact_public(contact)

    def list_contacts(
        self,
        *,
        org_id: str,
        search: str | None = None,
        archived: bool | None = False,
        page: int = 1,
        limit: int = 10,
    ) -> tuple[list[ContactPublic], int, int]:
        records = [
            c
            for c in self._where(self._contacts_by_id, organization_id=org_id)
            if c.organization_id == org_id
        ]
        if archived is not None:
            records = [c for c in records if c.is_archived == archived]

        if search and search.strip():
            q = search.strip().lower()
            records = [
                c
                for c in records
                if q in c.parent_name.lower()
                or (c.email and q in c.email.lower())
                or q in c.phone.lower()
                or any(q in s.lower() for s in c.student_names)
            ]

        records.sort(key=lambda c: c.created_at, reverse=True)
        paged, total, total_pages = _paginate(records, page, limit)
        return [self._to_contact_public(c) for c in paged], total, total_pages

    def update_contact(
        self, *, contact_id: str, org_id: str, payload: ContactUpdateRequest
    ) -> ContactPublic:
        contact = self.get_contact_for_org(contact_id=contact_id, org_id=org_id)
        updates = payload.model_dump(exclude_unset=True)
        # Required fields cannot be cleared; an explicit null means "no change".
        for field in ("parent_name", "phone", "student_names", "is_archived"):
            if field in updates and updates[field] is None:
                updates.pop(field)
        for field in ("parent_name", "phone"):
            if field in updates:
                updates[field] = updates[field].strip()
                if len(updates[field]) < 2:
                    raise BadRequestError(f"{field.replace('_', ' ').capitalize()} is too short.")
        if "notes" in updates and isinstance(updates["notes"], str):
            updates["notes"] = updates["notes"].strip() or None
        if "student_names" in updates:
            updates["student_names"] = list(
                dict.fromkeys(name.strip() for name in updates["student_names"] if name.strip())
            )
        updated = contact.model_copy(
            update={**updates, "updated_at": datetime.now(timezone.utc)}
        )
        self._contacts_by_id[contact_id] = updated
        return self._to_contact_public(updated)

    # --- Leads ---

    def _to_lead_public(self, lead: LeadRecord) -> LeadPublic:
        contact = self._contacts_by_id.get(lead.contact_id)
        return LeadPublic(
            **lead.model_dump(),
            contact_name=contact.parent_name if contact else None,
            contact_phone=contact.phone if contact else None,
            student_id=self._student_ids_by_lead_id.get(lead.id),
        )

    def create_lead(
        self, *, org_id: str, user: UserRecord, payload: LeadCreateRequest
    ) -> LeadPublic:
        contact = self.get_contact_for_org(contact_id=payload.contact_id, org_id=org_id)
        if contact.is_archived:
            raise BadRequestError("Restore this archived contact before adding an inquiry.")
        student_key = payload.student_name.strip().lower()
        subject_key = payload.subject.strip().lower()
        duplicate = next(
            (
                lead
                for lead in self._where(
                    self._leads_by_id, organization_id=org_id, contact_id=contact.id
                )
                if lead.stage != "Lost"
                and lead.student_name.strip().lower() == student_key
                and lead.subject.strip().lower() == subject_key
            ),
            None,
        )
        if duplicate is not None:
            raise ConflictError(
                f"{duplicate.student_name} already has an open {duplicate.subject} "
                f"inquiry for this parent (stage: {duplicate.stage})."
            )
        now = datetime.now(timezone.utc)
        lead = LeadRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            contact_id=contact.id,
            student_name=payload.student_name,
            grade=payload.grade,
            subject=payload.subject,
            source=payload.source,
            preferred_batch=payload.preferred_batch,
            stage="Inquiry",
            notes=payload.notes,
            created_at=now,
            updated_at=now,
        )
        self._leads_by_id[lead.id] = lead

        # Associate student name with parent contact if not already listed
        if payload.student_name not in contact.student_names:
            updated_contact = contact.model_copy(
                update={
                    "student_names": [*contact.student_names, payload.student_name],
                    "updated_at": now,
                }
            )
            self._contacts_by_id[contact.id] = updated_contact

        # Record initial stage activity
        self._record_activity(
            org_id=org_id,
            entity_type="lead",
            entity_id=lead.id,
            contact_id=contact.id,
            lead_id=lead.id,
            activity_type="stage_change",
            title="Lead created in Inquiry stage",
            description=f"Student {lead.student_name} ({lead.grade}, {lead.subject}) entered pipeline.",
            metadata={"from_stage": None, "to_stage": "Inquiry"},
            user=user,
        )
        return self._to_lead_public(lead)

    def get_lead_for_org(self, *, lead_id: str, org_id: str) -> LeadRecord:
        lead = self._leads_by_id.get(lead_id)
        if lead is None:
            raise NotFoundError("Lead not found.")
        if lead.organization_id != org_id:
            raise AuthorizationError("You do not have access to this lead.")
        return lead

    def get_lead_public_for_org(self, *, lead_id: str, org_id: str) -> LeadPublic:
        lead = self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        return self._to_lead_public(lead)

    def _filter_leads(
        self,
        *,
        org_id: str,
        search: str | None = None,
        source: str | None = None,
        contact_id: str | None = None,
    ) -> list[LeadRecord]:
        """Leads matching every filter except stage (shared by list and counts)."""
        records = [
            lead
            for lead in self._where(self._leads_by_id, organization_id=org_id)
            if lead.organization_id == org_id
        ]
        if source:
            records = [lead for lead in records if lead.source == source]
        if contact_id:
            records = [lead for lead in records if lead.contact_id == contact_id]

        if search and search.strip():
            q = search.strip().lower()
            # Load the organization's contacts once instead of once per lead.
            matching_contact_ids = {
                contact.id
                for contact in self._where(self._contacts_by_id, organization_id=org_id)
                if q in contact.parent_name.lower()
                or q in contact.phone.lower()
                or (contact.email is not None and q in contact.email.lower())
            }
            records = [
                lead
                for lead in records
                if q in lead.student_name.lower()
                or q in lead.grade.lower()
                or q in lead.subject.lower()
                or lead.contact_id in matching_contact_ids
            ]
        return records

    def list_leads(
        self,
        *,
        org_id: str,
        search: str | None = None,
        stage: str | None = None,
        source: str | None = None,
        contact_id: str | None = None,
        sort: str = "newest",
        page: int = 1,
        limit: int = 20,
    ) -> tuple[list[LeadPublic], int, int]:
        records = self._filter_leads(
            org_id=org_id, search=search, source=source, contact_id=contact_id
        )
        if stage:
            records = [lead for lead in records if lead.stage == stage]

        if sort == "oldest":
            records.sort(key=lambda lead: lead.created_at)
        elif sort == "updated":
            records.sort(key=lambda lead: lead.updated_at, reverse=True)
        elif sort == "name":
            records.sort(key=lambda lead: lead.student_name.lower())
        else:
            records.sort(key=lambda lead: lead.created_at, reverse=True)
        paged, total, total_pages = _paginate(records, page, limit)
        return [self._to_lead_public(lead) for lead in paged], total, total_pages

    def lead_stage_counts(
        self,
        *,
        org_id: str,
        search: str | None = None,
        source: str | None = None,
        contact_id: str | None = None,
    ) -> dict[str, int]:
        counts = {stage: 0 for stage in VALID_LEAD_STAGES}
        for lead in self._filter_leads(
            org_id=org_id, search=search, source=source, contact_id=contact_id
        ):
            counts[lead.stage] = counts.get(lead.stage, 0) + 1
        return counts

    def update_lead(
        self, *, lead_id: str, org_id: str, payload: LeadUpdateRequest
    ) -> LeadPublic:
        lead = self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        updates = payload.model_dump(exclude_unset=True)
        # Required fields cannot be cleared; an explicit null means "no change".
        for field in ("contact_id", "student_name", "grade", "subject", "source"):
            if field in updates and updates[field] is None:
                updates.pop(field)
        for field in ("student_name", "grade", "subject"):
            if field in updates:
                updates[field] = updates[field].strip()
                if not updates[field]:
                    raise BadRequestError(f"{field.replace('_', ' ').capitalize()} cannot be empty.")
        for field in ("preferred_batch", "notes"):
            if isinstance(updates.get(field), str):
                updates[field] = updates[field].strip() or None
        if "contact_id" in updates:
            self.get_contact_for_org(contact_id=updates["contact_id"], org_id=org_id)

        updated = lead.model_copy(
            update={**updates, "updated_at": datetime.now(timezone.utc)}
        )
        self._leads_by_id[lead_id] = updated
        return self._to_lead_public(updated)

    def delete_lead(self, *, lead_id: str, org_id: str) -> None:
        self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        if lead_id in self._student_ids_by_lead_id:
            raise ConflictError(
                "This lead has been converted to a student and cannot be deleted."
            )
        if self._where(self._trials_by_id, organization_id=org_id, lead_id=lead_id):
            raise ConflictError(
                "This lead has trial classes on record and cannot be deleted. "
                "Mark it as Lost instead."
            )
        for activity in self._where(
            self._activities_by_id, organization_id=org_id, lead_id=lead_id
        ):
            del self._activities_by_id[activity.id]
        del self._leads_by_id[lead_id]

    def transition_lead_stage(
        self,
        *,
        lead_id: str,
        org_id: str,
        user: UserRecord,
        payload: LeadStageTransitionRequest,
    ) -> LeadPublic:
        lead = self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        if payload.stage == lead.stage:
            raise BadRequestError(f"Lead is already in '{lead.stage}' stage.")

        allowed = ALLOWED_STAGE_TRANSITIONS.get(lead.stage, set())
        if payload.stage not in allowed:
            raise BadRequestError(
                f"Cannot transition lead from '{lead.stage}' to '{payload.stage}'."
            )

        if payload.stage == "Lost" and not payload.lost_reason:
            raise BadRequestError(
                "A lost_reason is required when moving a lead to 'Lost'."
            )

        from_stage = lead.stage
        lost_reason = payload.lost_reason if payload.stage == "Lost" else None
        updated = lead.model_copy(
            update={
                "stage": payload.stage,
                "lost_reason": lost_reason,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self._leads_by_id[lead_id] = updated

        desc = f"Moved from {from_stage} to {payload.stage}."
        if lost_reason:
            desc = f"{desc} Reason: {lost_reason}"

        self._record_activity(
            org_id=org_id,
            entity_type="lead",
            entity_id=lead.id,
            contact_id=lead.contact_id,
            lead_id=lead.id,
            activity_type="stage_change",
            title=f"Stage changed: {from_stage} -> {payload.stage}",
            description=desc,
            metadata={
                "from_stage": from_stage,
                "to_stage": payload.stage,
                "lost_reason": lost_reason,
            },
            user=user,
        )
        return self._to_lead_public(updated)

    # --- Activities ---

    def _record_activity(
        self,
        *,
        org_id: str,
        entity_type: str,
        entity_id: str,
        contact_id: str | None,
        lead_id: str | None,
        activity_type: str,
        title: str,
        description: str | None,
        metadata: dict | None,
        user: UserRecord,
    ) -> ActivityRecord:
        activity = ActivityRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            entity_type=entity_type,  # type: ignore[arg-type]
            entity_id=entity_id,
            contact_id=contact_id,
            lead_id=lead_id,
            type=activity_type,  # type: ignore[arg-type]
            title=title,
            description=description,
            metadata=metadata or {},
            created_by_id=user.id,
            created_by_name=user.name,
            created_at=datetime.now(timezone.utc),
        )
        self._activities_by_id[activity.id] = activity
        return activity

    def create_contact_activity(
        self,
        *,
        contact_id: str,
        org_id: str,
        user: UserRecord,
        payload: ActivityCreateRequest,
    ) -> ActivityRecord:
        self.get_contact_for_org(contact_id=contact_id, org_id=org_id)
        return self._record_activity(
            org_id=org_id,
            entity_type="contact",
            entity_id=contact_id,
            contact_id=contact_id,
            lead_id=None,
            activity_type=payload.type,
            title=payload.title,
            description=payload.description,
            metadata={},
            user=user,
        )

    def create_lead_activity(
        self,
        *,
        lead_id: str,
        org_id: str,
        user: UserRecord,
        payload: ActivityCreateRequest,
    ) -> ActivityRecord:
        lead = self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        return self._record_activity(
            org_id=org_id,
            entity_type="lead",
            entity_id=lead_id,
            contact_id=lead.contact_id,
            lead_id=lead_id,
            activity_type=payload.type,
            title=payload.title,
            description=payload.description,
            metadata={},
            user=user,
        )

    def list_contact_activities(
        self, *, contact_id: str, org_id: str
    ) -> list[ActivityRecord]:
        self.get_contact_for_org(contact_id=contact_id, org_id=org_id)
        items = [
            a
            for a in self._where(
                self._activities_by_id, organization_id=org_id, contact_id=contact_id
            )
            if a.organization_id == org_id and a.contact_id == contact_id
        ]
        items.sort(key=lambda a: a.created_at, reverse=True)
        return items

    def list_lead_activities(
        self, *, lead_id: str, org_id: str
    ) -> list[ActivityRecord]:
        self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        items = [
            a
            for a in self._where(
                self._activities_by_id, organization_id=org_id, lead_id=lead_id
            )
            if a.organization_id == org_id and a.lead_id == lead_id
        ]
        items.sort(key=lambda a: a.created_at, reverse=True)
        return items

    # --- Trials ---

    def _to_trial_public(self, trial: TrialRecord) -> TrialPublic:
        lead = self._leads_by_id.get(trial.lead_id)
        contact = (
            self._contacts_by_id.get(lead.contact_id) if lead else None
        )
        return TrialPublic(
            **trial.model_dump(),
            student_name=lead.student_name if lead else None,
            contact_id=lead.contact_id if lead else None,
            contact_name=contact.parent_name if contact else None,
        )

    def _ensure_no_trial_conflict(
        self,
        *,
        org_id: str,
        scheduled_date: date,
        scheduled_time: str,
        assigned_tutor: str,
        lead_id: str,
        exclude_trial_id: str | None = None,
    ) -> None:
        normalized_tutor = assigned_tutor.strip().lower()
        for existing in self._where(self._trials_by_id, organization_id=org_id):
            if existing.organization_id != org_id:
                continue
            if exclude_trial_id and existing.id == exclude_trial_id:
                continue
            if existing.status != "Scheduled":
                continue
            if (
                existing.scheduled_date == scheduled_date
                and existing.scheduled_time == scheduled_time
            ):
                if existing.assigned_tutor.strip().lower() == normalized_tutor:
                    raise ConflictError(
                        f"Tutor '{assigned_tutor}' already has a trial scheduled at {scheduled_date} {scheduled_time}."
                    )
                if existing.lead_id == lead_id:
                    raise ConflictError(
                        f"This lead already has a trial scheduled at {scheduled_date} {scheduled_time}."
                    )

    def create_trial(
        self, *, org_id: str, user: UserRecord, payload: TrialCreateRequest
    ) -> TrialPublic:
        lead = self.get_lead_for_org(lead_id=payload.lead_id, org_id=org_id)
        if lead.stage == "Enrolled":
            raise BadRequestError("This student is already enrolled; no trial is needed.")
        if lead.stage == "Lost":
            raise BadRequestError(
                "This lead is marked as Lost. Move it back to Inquiry or Qualified "
                "before scheduling a trial."
            )
        self._ensure_no_trial_conflict(
            org_id=org_id,
            scheduled_date=payload.scheduled_date,
            scheduled_time=payload.scheduled_time,
            assigned_tutor=payload.assigned_tutor,
            lead_id=lead.id,
        )
        now = datetime.now(timezone.utc)
        trial = TrialRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            lead_id=lead.id,
            scheduled_date=payload.scheduled_date,
            scheduled_time=payload.scheduled_time,
            subject=payload.subject,
            batch=payload.batch,
            assigned_tutor=payload.assigned_tutor,
            status="Scheduled",
            notes=payload.notes,
            created_at=now,
            updated_at=now,
        )
        self._trials_by_id[trial.id] = trial

        self._record_activity(
            org_id=org_id,
            entity_type="lead",
            entity_id=lead.id,
            contact_id=lead.contact_id,
            lead_id=lead.id,
            activity_type="trial_event",
            title=f"Trial scheduled: {trial.subject} ({trial.batch})",
            description=(
                f"Scheduled on {trial.scheduled_date} at {trial.scheduled_time} "
                f"with tutor {trial.assigned_tutor}."
            ),
            metadata={"trial_id": trial.id, "status": trial.status},
            user=user,
        )
        return self._to_trial_public(trial)

    def get_trial_for_org(self, *, trial_id: str, org_id: str) -> TrialRecord:
        trial = self._trials_by_id.get(trial_id)
        if trial is None:
            raise NotFoundError("Trial not found.")
        if trial.organization_id != org_id:
            raise AuthorizationError("You do not have access to this trial.")
        return trial

    def get_trial_public_for_org(self, *, trial_id: str, org_id: str) -> TrialPublic:
        trial = self.get_trial_for_org(trial_id=trial_id, org_id=org_id)
        return self._to_trial_public(trial)

    def list_trials(
        self,
        *,
        org_id: str,
        status_filter: str | None = None,
        lead_id: str | None = None,
        search: str | None = None,
    ) -> list[TrialPublic]:
        records = [
            t
            for t in self._where(self._trials_by_id, organization_id=org_id)
            if t.organization_id == org_id
        ]
        if status_filter:
            records = [t for t in records if t.status == status_filter]
        if lead_id:
            records = [t for t in records if t.lead_id == lead_id]
        if search and search.strip():
            q = search.strip().lower()
            filtered = []
            for t in records:
                lead = self._leads_by_id.get(t.lead_id)
                student_match = lead is not None and q in lead.student_name.lower()
                if (
                    q in t.subject.lower()
                    or q in t.batch.lower()
                    or q in t.assigned_tutor.lower()
                    or student_match
                ):
                    filtered.append(t)
            records = filtered

        records.sort(key=lambda t: (t.scheduled_date, t.scheduled_time))
        return [self._to_trial_public(t) for t in records]

    def update_trial(
        self,
        *,
        trial_id: str,
        org_id: str,
        user: UserRecord,
        payload: TrialUpdateRequest,
    ) -> TrialPublic:
        trial = self.get_trial_for_org(trial_id=trial_id, org_id=org_id)
        updates = payload.model_dump(exclude_unset=True)
        next_date = updates.get("scheduled_date", trial.scheduled_date)
        next_time = updates.get("scheduled_time", trial.scheduled_time)
        next_tutor = updates.get("assigned_tutor", trial.assigned_tutor)
        next_status = updates.get("status", trial.status)

        if next_status == "Scheduled":
            self._ensure_no_trial_conflict(
                org_id=org_id,
                scheduled_date=next_date,
                scheduled_time=next_time,
                assigned_tutor=next_tutor,
                lead_id=trial.lead_id,
                exclude_trial_id=trial.id,
            )

        updated = trial.model_copy(
            update={**updates, "updated_at": datetime.now(timezone.utc)}
        )
        self._trials_by_id[trial_id] = updated

        if "status" in updates and updates["status"] != trial.status:
            lead = self._leads_by_id.get(trial.lead_id)
            self._record_activity(
                org_id=org_id,
                entity_type="lead",
                entity_id=trial.lead_id,
                contact_id=lead.contact_id if lead else None,
                lead_id=trial.lead_id,
                activity_type="trial_event",
                title=f"Trial marked as {updated.status}",
                description=f"Trial on {updated.scheduled_date} at {updated.scheduled_time}.",
                metadata={"trial_id": trial.id, "status": updated.status},
                user=user,
            )
        return self._to_trial_public(updated)

    def record_trial_outcome(
        self,
        *,
        trial_id: str,
        org_id: str,
        user: UserRecord,
        payload: TrialOutcomeRequest,
    ) -> TrialPublic:
        trial = self.get_trial_for_org(trial_id=trial_id, org_id=org_id)
        if trial.status == "Cancelled":
            raise BadRequestError("An outcome cannot be recorded for a cancelled trial.")
        updated = trial.model_copy(
            update={
                "status": payload.status,
                # A no-show means the student did not attend, whatever was ticked.
                "attendance": payload.attendance and payload.status != "No-show",
                "tutor_feedback": payload.tutor_feedback,
                "parent_feedback": payload.parent_feedback,
                "outcome": payload.outcome,
                "follow_up_date": payload.follow_up_date,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self._trials_by_id[trial_id] = updated

        lead = self._leads_by_id.get(trial.lead_id)
        follow_up_note = (
            f" Follow-up: {payload.follow_up_date}." if payload.follow_up_date else ""
        )
        self._record_activity(
            org_id=org_id,
            entity_type="lead",
            entity_id=trial.lead_id,
            contact_id=lead.contact_id if lead else None,
            lead_id=trial.lead_id,
            activity_type="trial_event",
            title=f"Trial outcome recorded: {payload.outcome}",
            description=(
                f"Status: {payload.status}, Attended: {'Yes' if updated.attendance else 'No'}."
                f"{follow_up_note}"
            ),
            metadata={
                "trial_id": trial.id,
                "status": payload.status,
                "outcome": payload.outcome,
                "attendance": updated.attendance,
                "follow_up_date": (
                    payload.follow_up_date.isoformat()
                    if payload.follow_up_date
                    else None
                ),
            },
            user=user,
        )
        return self._to_trial_public(updated)

    # --- Students & Lead Conversion ---

    def _to_student_public(self, student: StudentRecord) -> StudentPublic:
        contact = self._contacts_by_id.get(student.contact_id)
        return StudentPublic(
            **student.model_dump(),
            contact_name=contact.parent_name if contact else None,
            contact_phone=contact.phone if contact else None,
        )

    def convert_lead_to_student(
        self,
        *,
        lead_id: str,
        org_id: str,
        user: UserRecord,
        payload: ConvertLeadRequest | None = None,
    ) -> StudentPublic:
        lead = self.get_lead_for_org(lead_id=lead_id, org_id=org_id)

        if lead.id in self._student_ids_by_lead_id:
            raise ConflictError("Lead has already been converted to a student.")

        if lead.stage not in {"Qualified", "Trial", "Enrolled"}:
            raise BadRequestError(
                "Only Qualified, Trial, or Enrolled leads can be converted to students."
            )

        contact = self.get_contact_for_org(contact_id=lead.contact_id, org_id=org_id)
        now = datetime.now(timezone.utc)
        resolved_batch = (
            payload.batch if payload and payload.batch else lead.preferred_batch
        )
        resolved_notes = payload.notes if payload and payload.notes else lead.notes

        student = StudentRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            lead_id=lead.id,
            contact_id=contact.id,
            student_name=lead.student_name,
            grade=lead.grade,
            subject=lead.subject,
            batch=resolved_batch,
            lifecycle_status="Active",
            notes=resolved_notes,
            enrolled_at=now,
            created_at=now,
            updated_at=now,
        )

        # Persist atomically in memory and preserve original lead & history
        self._students_by_id[student.id] = student
        self._student_ids_by_lead_id[lead.id] = student.id
        self.cancel_trial_followups(org_id=org_id, lead_id=lead.id)

        if lead.stage != "Enrolled":
            previous_stage = lead.stage
            updated_lead = lead.model_copy(
                update={"stage": "Enrolled", "updated_at": now}
            )
            self._leads_by_id[lead.id] = updated_lead
            self._record_activity(
                org_id=org_id,
                entity_type="lead",
                entity_id=lead.id,
                contact_id=contact.id,
                lead_id=lead.id,
                activity_type="stage_change",
                title=f"Stage changed: {previous_stage} -> Enrolled",
                description="Lead converted to an Active student.",
                metadata={
                    "from_stage": previous_stage,
                    "to_stage": "Enrolled",
                    "student_id": student.id,
                },
                user=user,
            )

        if lead.student_name not in contact.student_names:
            self._contacts_by_id[contact.id] = contact.model_copy(
                update={
                    "student_names": [*contact.student_names, lead.student_name],
                    "updated_at": now,
                }
            )

        self._record_activity(
            org_id=org_id,
            entity_type="contact",
            entity_id=contact.id,
            contact_id=contact.id,
            lead_id=lead.id,
            activity_type="trial_event",
            title=f"Student enrolled: {student.student_name}",
            description=f"Lifecycle status set to Active ({student.grade}, {student.subject}).",
            metadata={"student_id": student.id, "lifecycle_status": "Active"},
            user=user,
        )
        return self._to_student_public(student)

    def list_students(
        self,
        *,
        org_id: str,
        lifecycle_status: str | None = None,
        search: str | None = None,
        limit: int | None = None,
    ) -> list[StudentPublic]:
        records = [
            s
            for s in self._where(self._students_by_id, organization_id=org_id)
            if s.organization_id == org_id
        ]
        if lifecycle_status:
            records = [s for s in records if s.lifecycle_status == lifecycle_status]
        if search and search.strip():
            q = search.strip().lower()
            records = [
                s
                for s in records
                if q in s.student_name.lower()
                or q in s.grade.lower()
                or q in s.subject.lower()
            ]
        records.sort(key=lambda s: s.enrolled_at, reverse=True)
        if limit is not None:
            records = records[:limit]
        return [self._to_student_public(s) for s in records]

    def get_student_public_for_org(
        self, *, student_id: str, org_id: str
    ) -> StudentPublic:
        student = self._students_by_id.get(student_id)
        if student is None:
            raise NotFoundError("Student not found.")
        if student.organization_id != org_id:
            raise AuthorizationError("You do not have access to this student.")
        return self._to_student_public(student)

    def update_student(
        self, *, student_id: str, org_id: str, user: UserRecord, payload: StudentUpdateRequest
    ) -> StudentPublic:
        self.get_student_public_for_org(student_id=student_id, org_id=org_id)
        student = self._students_by_id[student_id]
        updates = payload.model_dump(exclude_unset=True)
        if updates.get("lifecycle_status") is None:
            updates.pop("lifecycle_status", None)
        if "notes" in updates and isinstance(updates["notes"], str):
            updates["notes"] = updates["notes"].strip() or None
        if not updates:
            return self._to_student_public(student)
        updated = student.model_copy(
            update={**updates, "updated_at": datetime.now(timezone.utc)}
        )
        self._students_by_id[student_id] = updated
        if updated.lifecycle_status != student.lifecycle_status:
            self._record_activity(
                org_id=org_id,
                entity_type="lead",
                entity_id=student.lead_id,
                contact_id=student.contact_id,
                lead_id=student.lead_id,
                activity_type="note",
                title=f"Student status changed to {updated.lifecycle_status}",
                description=(
                    f"{student.student_name} moved from {student.lifecycle_status} "
                    f"to {updated.lifecycle_status}."
                ),
                metadata={
                    "student_id": student.id,
                    "status": updated.lifecycle_status,
                },
                user=user,
            )
        return self._to_student_public(updated)

    # --- Batches ---

    def _to_batch_public(self, batch: BatchRecord) -> BatchPublic:
        student_ids = sorted(self._batch_student_ids.get(batch.id, set()))
        return BatchPublic(
            **batch.model_dump(),
            enrolled_student_count=len(student_ids),
            student_ids=student_ids,
        )

    def _student_batch_label(self, student_id: str) -> str | None:
        names = sorted(
            self._batches_by_id[batch_id].name
            for batch_id, student_ids in self._batch_student_ids.items()
            if student_id in student_ids and batch_id in self._batches_by_id
        )
        return names[0] if names else None

    def get_batch_for_org(self, *, batch_id: str, org_id: str) -> BatchRecord:
        batch = self._batches_by_id.get(batch_id)
        if batch is None:
            raise NotFoundError("Batch not found.")
        if batch.organization_id != org_id:
            raise AuthorizationError("You do not have access to this batch.")
        return batch

    def get_batch_public_for_org(self, *, batch_id: str, org_id: str) -> BatchPublic:
        return self._to_batch_public(self.get_batch_for_org(batch_id=batch_id, org_id=org_id))

    def list_batches(self, *, org_id: str, search: str | None = None) -> list[BatchPublic]:
        records = [
            b
            for b in self._where(self._batches_by_id, organization_id=org_id)
            if b.organization_id == org_id
        ]
        if search and search.strip():
            query = search.strip().lower()
            records = [
                b for b in records
                if query in b.name.lower()
                or query in b.subject.lower()
                or query in b.grade.lower()
                or query in b.assigned_tutor.lower()
            ]
        records.sort(key=lambda b: (b.name.lower(), b.created_at))
        return [self._to_batch_public(batch) for batch in records]

    def create_batch(self, *, org_id: str, payload: BatchCreateRequest) -> BatchPublic:
        now = datetime.now(timezone.utc)
        batch = BatchRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            **payload.model_dump(),
            created_at=now,
            updated_at=now,
        )
        self._batches_by_id[batch.id] = batch
        self._batch_student_ids[batch.id] = set()
        return self._to_batch_public(batch)

    def update_batch(
        self, *, batch_id: str, org_id: str, payload: BatchUpdateRequest
    ) -> BatchPublic:
        batch = self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
        updates = payload.model_dump(exclude_unset=True)
        if updates.get("capacity", batch.capacity) < len(self._batch_student_ids.get(batch_id, set())):
            raise BadRequestError("Batch capacity cannot be less than its enrolled student count.")
        updated = batch.model_copy(update={**updates, "updated_at": datetime.now(timezone.utc)})
        self._batches_by_id[batch_id] = updated
        return self._to_batch_public(updated)

    def delete_batch(self, *, batch_id: str, org_id: str) -> None:
        self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
        if self._where(
            self._attendance_sessions_by_id, organization_id=org_id, batch_id=batch_id
        ):
            raise ConflictError("Batch has attendance history and cannot be deleted.")
        if self._where(self._tests_by_id, organization_id=org_id, batch_id=batch_id):
            raise ConflictError("Batch has assigned tests and cannot be deleted.")
        student_ids = self._batch_student_ids.pop(batch_id, set())
        del self._batches_by_id[batch_id]
        for student_id in student_ids:
            student = self._students_by_id.get(student_id)
            if student is not None:
                self._students_by_id[student_id] = student.model_copy(
                    update={
                        "batch": self._student_batch_label(student_id),
                        "updated_at": datetime.now(timezone.utc),
                    }
                )

    def assign_student_to_batch(
        self, *, batch_id: str, student_id: str, org_id: str
    ) -> BatchPublic:
        batch = self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
        members = self._batch_student_ids.setdefault(batch_id, set())
        if len(members) >= batch.capacity:
            raise ConflictError("Batch capacity has been reached.")
        student = self._students_by_id.get(student_id)
        if student is None:
            raise NotFoundError("Student not found.")
        if student.organization_id != org_id:
            raise AuthorizationError("You do not have access to this student.")
        if student_id in members:
            raise ConflictError("Student is already assigned to this batch.")
        members.add(student_id)
        self._students_by_id[student_id] = student.model_copy(
            update={
                "batch": self._student_batch_label(student_id),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        return self._to_batch_public(batch)

    def remove_student_from_batch(
        self, *, batch_id: str, student_id: str, org_id: str
    ) -> BatchPublic:
        batch = self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
        members = self._batch_student_ids.setdefault(batch_id, set())
        if student_id not in members:
            raise NotFoundError("Student is not assigned to this batch.")
        members.remove(student_id)
        student = self._students_by_id.get(student_id)
        if student is not None:
            self._students_by_id[student_id] = student.model_copy(
                update={
                    "batch": self._student_batch_label(student_id),
                    "updated_at": datetime.now(timezone.utc),
                }
            )
        return self._to_batch_public(batch)

    def list_batch_students(self, *, batch_id: str, org_id: str) -> list[StudentPublic]:
        self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
        students = [
            self._students_by_id[student_id]
            for student_id in self._batch_student_ids.get(batch_id, set())
            if student_id in self._students_by_id
        ]
        students.sort(key=lambda item: item.student_name.lower())
        return [self._to_student_public(student) for student in students]

    # --- Attendance ---

    def _get_attendance_session(self, *, session_id: str, org_id: str) -> AttendanceSessionRecord:
        session = self._attendance_sessions_by_id.get(session_id)
        if session is None:
            raise NotFoundError("Attendance session not found.")
        if session.organization_id != org_id:
            raise AuthorizationError("You do not have access to this attendance session.")
        return session

    def _to_attendance_entry_public(self, entry: AttendanceEntryRecord) -> AttendanceEntryPublic:
        session = self._attendance_sessions_by_id[entry.session_id]
        student = self._students_by_id[entry.student_id]
        batch = self._batches_by_id[entry.batch_id]
        return AttendanceEntryPublic(
            **entry.model_dump(),
            student_name=student.student_name,
            session_date=session.session_date,
            batch_name=batch.name,
        )

    def _to_attendance_session_public(self, session: AttendanceSessionRecord) -> AttendanceSessionPublic:
        entries = [
            entry
            for entry in self._where(
                self._attendance_entries_by_id,
                organization_id=session.organization_id,
                session_id=session.id,
            )
            if entry.session_id == session.id
        ]
        attended = sum(entry.status in {"Present", "Late"} for entry in entries)
        batch = self._batches_by_id[session.batch_id]
        return AttendanceSessionPublic(
            **session.model_dump(),
            batch_name=batch.name,
            record_count=len(entries),
            attendance_percentage=round(attended * 100 / len(entries), 2) if entries else 0,
        )

    def create_attendance_session(
        self, *, org_id: str, user: UserRecord, payload: AttendanceSessionCreateRequest
    ) -> AttendanceSessionPublic:
        self.get_batch_for_org(batch_id=payload.batch_id, org_id=org_id)
        session = AttendanceSessionRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            batch_id=payload.batch_id,
            session_date=payload.session_date,
            topic=payload.topic,
            created_by=user.id,
            created_at=datetime.now(timezone.utc),
        )
        self._attendance_sessions_by_id[session.id] = session
        return self._to_attendance_session_public(session)

    def get_attendance_session(
        self, *, session_id: str, org_id: str
    ) -> AttendanceSessionPublic:
        return self._to_attendance_session_public(
            self._get_attendance_session(session_id=session_id, org_id=org_id)
        )

    def list_attendance_sessions(
        self, *, org_id: str, batch_id: str | None = None,
        from_date: date | None = None, to_date: date | None = None,
    ) -> list[AttendanceSessionPublic]:
        records = [
            s
            for s in self._where(self._attendance_sessions_by_id, organization_id=org_id)
            if s.organization_id == org_id
        ]
        if batch_id:
            self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
            records = [s for s in records if s.batch_id == batch_id]
        if from_date:
            records = [s for s in records if s.session_date >= from_date]
        if to_date:
            records = [s for s in records if s.session_date <= to_date]
        records.sort(key=lambda s: (s.session_date, s.created_at), reverse=True)
        return [self._to_attendance_session_public(s) for s in records]

    def create_attendance_entry(
        self, *, session_id: str, org_id: str, user: UserRecord,
        payload: AttendanceEntryCreateRequest,
    ) -> AttendanceEntryPublic:
        session = self._get_attendance_session(session_id=session_id, org_id=org_id)
        student = self._students_by_id.get(payload.student_id)
        if student is None:
            raise NotFoundError("Student not found.")
        if student.organization_id != org_id:
            raise AuthorizationError("You do not have access to this student.")
        if payload.student_id not in self._batch_student_ids.get(session.batch_id, set()):
            raise BadRequestError("Student is not assigned to this batch.")
        key = (session_id, payload.student_id)
        if key in self._attendance_entry_ids_by_session_student:
            raise ConflictError("Attendance has already been recorded for this student in this session.")
        entry = AttendanceEntryRecord(
            id=str(uuid.uuid4()), organization_id=org_id, session_id=session_id,
            batch_id=session.batch_id, student_id=payload.student_id,
            status=payload.status, marked_by=user.id, marked_at=datetime.now(timezone.utc),
        )
        self._attendance_entries_by_id[entry.id] = entry
        self._attendance_entry_ids_by_session_student[key] = entry.id
        return self._to_attendance_entry_public(entry)

    def update_attendance_entry(
        self, *, session_id: str, student_id: str, org_id: str, user: UserRecord,
        payload: AttendanceEntryUpdateRequest,
    ) -> AttendanceEntryPublic:
        self._get_attendance_session(session_id=session_id, org_id=org_id)
        entry_id = self._attendance_entry_ids_by_session_student.get((session_id, student_id))
        if entry_id is None:
            raise NotFoundError("Attendance entry not found.")
        entry = self._attendance_entries_by_id[entry_id]
        updated = entry.model_copy(
            update={"status": payload.status, "marked_by": user.id, "marked_at": datetime.now(timezone.utc)}
        )
        self._attendance_entries_by_id[entry_id] = updated
        return self._to_attendance_entry_public(updated)

    def list_attendance_entries(
        self, *, org_id: str, batch_id: str | None = None, student_id: str | None = None,
        from_date: date | None = None, to_date: date | None = None, status_filter: str | None = None,
    ) -> list[AttendanceEntryPublic]:
        records = [
            e
            for e in self._where(self._attendance_entries_by_id, organization_id=org_id)
            if e.organization_id == org_id
        ]
        if batch_id:
            self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
            records = [e for e in records if e.batch_id == batch_id]
        if student_id:
            self.get_student_public_for_org(student_id=student_id, org_id=org_id)
            records = [e for e in records if e.student_id == student_id]
        if from_date:
            records = [e for e in records if self._attendance_sessions_by_id[e.session_id].session_date >= from_date]
        if to_date:
            records = [e for e in records if self._attendance_sessions_by_id[e.session_id].session_date <= to_date]
        if status_filter:
            records = [e for e in records if e.status == status_filter]
        records.sort(key=lambda e: (self._attendance_sessions_by_id[e.session_id].session_date, e.marked_at), reverse=True)
        return [self._to_attendance_entry_public(entry) for entry in records]

    def list_attendance_session_entries(
        self, *, session_id: str, org_id: str
    ) -> list[AttendanceEntryPublic]:
        self._get_attendance_session(session_id=session_id, org_id=org_id)
        records = [
            entry
            for entry in self._where(
                self._attendance_entries_by_id, organization_id=org_id, session_id=session_id
            )
            if entry.organization_id == org_id and entry.session_id == session_id
        ]
        records.sort(key=lambda entry: self._students_by_id[entry.student_id].student_name.lower())
        return [self._to_attendance_entry_public(entry) for entry in records]

    def attendance_summary(
        self, *, org_id: str, batch_id: str | None = None, student_id: str | None = None,
        from_date: date | None = None, to_date: date | None = None,
    ) -> AttendanceSummary:
        entries = self.list_attendance_entries(
            org_id=org_id, batch_id=batch_id, student_id=student_id,
            from_date=from_date, to_date=to_date,
        )
        sessions = [
            session
            for session in self._where(self._attendance_sessions_by_id, organization_id=org_id)
            if session.organization_id == org_id
            and (batch_id is None or session.batch_id == batch_id)
            and (from_date is None or session.session_date >= from_date)
            and (to_date is None or session.session_date <= to_date)
            and (student_id is None or (session.id, student_id) in self._attendance_entry_ids_by_session_student)
        ]
        present = sum(entry.status == "Present" for entry in entries)
        absent = sum(entry.status == "Absent" for entry in entries)
        late = sum(entry.status == "Late" for entry in entries)
        attended = present + late
        return AttendanceSummary(
            total_sessions=len(sessions),
            marked_entries=len(entries),
            present_count=present,
            absent_count=absent,
            late_count=late,
            attendance_percentage=round(attended * 100 / len(entries), 2) if entries else 0,
        )

    # --- Tests and academic performance ---

    def _get_test_for_org(self, *, test_id: str, org_id: str) -> TestRecord:
        test = self._tests_by_id.get(test_id)
        if test is None:
            raise NotFoundError("Test not found.")
        if test.organization_id != org_id:
            raise AuthorizationError("You do not have access to this test.")
        return test

    def _to_test_public(self, test: TestRecord) -> TestPublic:
        return TestPublic(
            **test.model_dump(),
            batch_name=self._batches_by_id[test.batch_id].name,
            result_count=len(
                self._where(
                    self._test_results_by_id,
                    organization_id=test.organization_id,
                    test_id=test.id,
                )
            ),
        )

    def create_test(self, *, org_id: str, user: UserRecord, payload: TestCreateRequest) -> TestPublic:
        self.get_batch_for_org(batch_id=payload.batch_id, org_id=org_id)
        now = datetime.now(timezone.utc)
        test = TestRecord(
            id=str(uuid.uuid4()), organization_id=org_id, assigned_by=user.id,
            **payload.model_dump(), created_at=now, updated_at=now,
        )
        self._tests_by_id[test.id] = test
        return self._to_test_public(test)

    def list_tests(
        self, *, org_id: str, batch_id: str | None = None, student_id: str | None = None
    ) -> list[TestPublic]:
        tests = [
            t
            for t in self._where(self._tests_by_id, organization_id=org_id)
            if t.organization_id == org_id
        ]
        if batch_id:
            self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
            tests = [t for t in tests if t.batch_id == batch_id]
        if student_id:
            self.get_student_public_for_org(student_id=student_id, org_id=org_id)
            tests = [
                t for t in tests
                if (t.id, student_id) in self._test_result_ids_by_test_student
                or student_id in self._batch_student_ids.get(t.batch_id, set())
            ]
        tests.sort(key=lambda t: (t.test_date, t.created_at), reverse=True)
        return [self._to_test_public(test) for test in tests]

    def get_test_public_for_org(self, *, test_id: str, org_id: str) -> TestPublic:
        return self._to_test_public(self._get_test_for_org(test_id=test_id, org_id=org_id))

    def update_test(
        self, *, test_id: str, org_id: str, payload: TestUpdateRequest
    ) -> TestPublic:
        test = self._get_test_for_org(test_id=test_id, org_id=org_id)
        updates = payload.model_dump(exclude_unset=True)
        if "batch_id" in updates:
            self.get_batch_for_org(batch_id=updates["batch_id"], org_id=org_id)
            if self._where(self._test_results_by_id, organization_id=org_id, test_id=test_id):
                raise ConflictError("A test with recorded results cannot be reassigned to another batch.")
        max_marks = updates.get("max_marks", test.max_marks)
        if any(
            result.marks > max_marks
            for result in self._where(
                self._test_results_by_id, organization_id=org_id, test_id=test_id
            )
        ):
            raise BadRequestError("Maximum marks cannot be lower than an already recorded score.")
        updated = test.model_copy(update={**updates, "updated_at": datetime.now(timezone.utc)})
        self._tests_by_id[test_id] = updated
        if max_marks != test.max_marks:
            now = datetime.now(timezone.utc)
            for result in self._where(
                self._test_results_by_id, organization_id=org_id, test_id=test_id
            ):
                result_id = result.id
                if result.test_id == test_id:
                    self._test_results_by_id[result_id] = result.model_copy(
                        update={
                            "percentage": round(result.marks * 100 / max_marks, 2),
                            "updated_at": now,
                        }
                    )
        return self._to_test_public(updated)

    def delete_test(self, *, test_id: str, org_id: str) -> None:
        self._get_test_for_org(test_id=test_id, org_id=org_id)
        for result in self._where(
            self._test_results_by_id, organization_id=org_id, test_id=test_id
        ):
            result_id = result.id
            if result.test_id == test_id:
                del self._test_results_by_id[result_id]
                self._test_result_ids_by_test_student.pop((test_id, result.student_id), None)
        del self._tests_by_id[test_id]

    def _to_test_result_public(self, result: TestResultRecord) -> TestResultPublic:
        student = self._students_by_id[result.student_id]
        test = self._tests_by_id[result.test_id]
        return TestResultPublic(
            **result.model_dump(), student_name=student.student_name,
            test_title=test.title, test_date=test.test_date, max_marks=test.max_marks,
        )

    def create_test_result(
        self, *, test_id: str, org_id: str, user: UserRecord, payload: TestResultCreateRequest
    ) -> TestResultPublic:
        test = self._get_test_for_org(test_id=test_id, org_id=org_id)
        student = self._students_by_id.get(payload.student_id)
        if student is None:
            raise NotFoundError("Student not found.")
        if student.organization_id != org_id:
            raise AuthorizationError("You do not have access to this student.")
        if payload.student_id not in self._batch_student_ids.get(test.batch_id, set()):
            raise BadRequestError("Student is not assigned to this test's batch.")
        if payload.marks > test.max_marks:
            raise BadRequestError("Marks cannot exceed the test maximum.")
        key = (test_id, payload.student_id)
        if key in self._test_result_ids_by_test_student:
            raise ConflictError("A result has already been recorded for this student.")
        now = datetime.now(timezone.utc)
        result = TestResultRecord(
            id=str(uuid.uuid4()), organization_id=org_id, test_id=test_id,
            batch_id=test.batch_id, student_id=payload.student_id, marks=payload.marks,
            percentage=round(payload.marks * 100 / test.max_marks, 2),
            recorded_by=user.id, recorded_at=now, updated_at=now,
        )
        self._test_results_by_id[result.id] = result
        self._test_result_ids_by_test_student[key] = result.id
        return self._to_test_result_public(result)

    def update_test_result(
        self, *, test_id: str, student_id: str, org_id: str, user: UserRecord,
        payload: TestResultUpdateRequest,
    ) -> TestResultPublic:
        test = self._get_test_for_org(test_id=test_id, org_id=org_id)
        result_id = self._test_result_ids_by_test_student.get((test_id, student_id))
        if result_id is None:
            raise NotFoundError("Test result not found.")
        if payload.marks > test.max_marks:
            raise BadRequestError("Marks cannot exceed the test maximum.")
        result = self._test_results_by_id[result_id]
        updated = result.model_copy(update={
            "marks": payload.marks,
            "percentage": round(payload.marks * 100 / test.max_marks, 2),
            "recorded_by": user.id,
            "updated_at": datetime.now(timezone.utc),
        })
        self._test_results_by_id[result_id] = updated
        return self._to_test_result_public(updated)

    def list_test_results(
        self, *, test_id: str, org_id: str
    ) -> list[TestResultPublic]:
        self._get_test_for_org(test_id=test_id, org_id=org_id)
        results = [
            r
            for r in self._where(
                self._test_results_by_id, organization_id=org_id, test_id=test_id
            )
            if r.test_id == test_id
        ]
        results.sort(key=lambda r: self._students_by_id[r.student_id].student_name.lower())
        return [self._to_test_result_public(result) for result in results]

    def get_student_performance(self, *, student_id: str, org_id: str) -> StudentPerformance:
        student = self._students_by_id.get(student_id)
        if student is None:
            raise NotFoundError("Student not found.")
        if student.organization_id != org_id:
            raise AuthorizationError("You do not have access to this student.")
        results = [
            r
            for r in self._where(
                self._test_results_by_id, organization_id=org_id, student_id=student_id
            )
            if r.student_id == student_id
        ]
        results.sort(key=lambda r: (self._tests_by_id[r.test_id].test_date, r.recorded_at))
        points = [
            PerformancePoint(
                test_id=result.test_id,
                test_title=self._tests_by_id[result.test_id].title,
                test_date=self._tests_by_id[result.test_id].test_date,
                marks=result.marks,
                max_marks=self._tests_by_id[result.test_id].max_marks,
                percentage=result.percentage,
            )
            for result in results
        ]
        return StudentPerformance(
            student_id=student_id,
            student_name=student.student_name,
            average_percentage=round(
                sum(
                    result.marks * 100 / self._tests_by_id[result.test_id].max_marks
                    for result in results
                )
                / len(results),
                2,
            ) if results else 0,
            trend=points,
        )

    # --- Fees and external payment records ---

    def _get_fee_for_org(self, *, fee_id: str, org_id: str) -> FeeRecord:
        fee = self._fees_by_id.get(fee_id)
        if fee is None:
            raise NotFoundError("Fee not found.")
        if fee.organization_id != org_id:
            raise AuthorizationError("You do not have access to this fee.")
        return fee

    def _get_payment_for_org(self, *, payment_id: str, org_id: str) -> PaymentRecord:
        payment = self._payments_by_id.get(payment_id)
        if payment is None:
            raise NotFoundError("Payment not found.")
        if payment.organization_id != org_id:
            raise AuthorizationError("You do not have access to this payment.")
        return payment

    def _fee_paid_amount(self, fee_id: str) -> float:
        paid = sum(
            payment.amount
            if payment.record_type == "payment"
            else -payment.amount
            for payment in self._where(self._payments_by_id, fee_id=fee_id)
            if payment.fee_id == fee_id
        )
        return round(paid, 2)

    def _to_fee_public(self, fee: FeeRecord) -> FeePublic:
        payments = [
            payment
            for payment in self._where(
                self._payments_by_id, organization_id=fee.organization_id, fee_id=fee.id
            )
            if payment.fee_id == fee.id
        ]
        paid_total = round(
            sum(payment.amount if payment.record_type == "payment" else -payment.amount for payment in payments),
            2,
        )
        installment_public = []
        for installment in fee.installments:
            installment_paid = round(
                sum(
                    payment.amount if payment.record_type == "payment" else -payment.amount
                    for payment in payments
                    if payment.installment_id == installment.id
                ),
                2,
            )
            installment_outstanding = round(installment.amount - installment_paid, 2)
            installment_public.append(
                InstallmentPublic(
                    **installment.model_dump(),
                    paid_amount=installment_paid,
                    outstanding_amount=installment_outstanding,
                    status=self._fee_status(installment_paid, installment.amount),
                )
            )
        outstanding = round(fee.amount - paid_total, 2)
        student = self._students_by_id[fee.student_id]
        return FeePublic(
            **fee.model_dump(exclude={"total_paid", "installments"}),
            total_paid=paid_total,
            installments=installment_public,
            student_name=student.student_name,
            outstanding_amount=outstanding,
            status=self._fee_status(paid_total, fee.amount),
        )

    @staticmethod
    def _fee_status(paid: float, amount: float) -> FeeStatus:
        if paid <= 0:
            return "unpaid"
        return "paid" if paid >= amount else "partial"

    def create_fee(
        self, *, org_id: str, user: UserRecord, payload: FeeCreateRequest
    ) -> FeePublic:
        student = self._students_by_id.get(payload.student_id)
        if student is None:
            raise NotFoundError("Student not found.")
        if student.organization_id != org_id:
            raise AuthorizationError("You do not have access to this student.")
        installments = [
            {
                "id": str(uuid.uuid4()),
                **item.model_dump(),
            }
            for item in payload.installments
        ]
        if payload.fee_type == "one_time":
            installments = [
                {
                    "id": str(uuid.uuid4()),
                    "due_date": date.today(),
                    "amount": payload.amount,
                }
            ]
        fee = FeeRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            student_id=student.id,
            title=payload.title,
            fee_type=payload.fee_type,
            amount=payload.amount,
            installments=installments,
            total_paid=0,
            created_by=user.id,
            created_at=datetime.now(timezone.utc),
        )
        self._fees_by_id[fee.id] = fee
        return self._to_fee_public(fee)

    def list_fees(
        self, *, org_id: str, student_id: str | None = None, status_filter: str | None = None
    ) -> list[FeePublic]:
        if student_id:
            self.get_student_public_for_org(student_id=student_id, org_id=org_id)
        fees = [
            fee
            for fee in self._where(self._fees_by_id, organization_id=org_id)
            if fee.organization_id == org_id and (student_id is None or fee.student_id == student_id)
        ]
        records = [self._to_fee_public(fee) for fee in fees]
        if status_filter:
            records = [fee for fee in records if fee.status == status_filter]
        records.sort(key=lambda fee: fee.created_at, reverse=True)
        return records

    def get_fee_public_for_org(self, *, fee_id: str, org_id: str) -> FeePublic:
        return self._to_fee_public(self._get_fee_for_org(fee_id=fee_id, org_id=org_id))

    def _to_payment_public(self, payment: PaymentRecord) -> PaymentPublic:
        fee = self._fees_by_id[payment.fee_id]
        student = self._students_by_id[payment.student_id]
        reversed_by = next(
            (
                record.id
                for record in self._where(
                    self._payments_by_id,
                    organization_id=payment.organization_id,
                    reverses_payment_id=payment.id,
                )
                if record.reverses_payment_id == payment.id
            ),
            None,
        )
        return PaymentPublic(
            **payment.model_dump(),
            student_name=student.student_name,
            fee_title=fee.title,
            status="reversed" if reversed_by or payment.record_type == "reversal" else "confirmed",
            reversed_by=reversed_by,
        )

    def create_payment(
        self,
        *,
        fee_id: str,
        org_id: str,
        user: UserRecord,
        payload: PaymentCreateRequest,
    ) -> PaymentPublic:
        with self._fee_lock:
            fee = self._get_fee_for_org(fee_id=fee_id, org_id=org_id)
            installment_id = payload.installment_id
            if fee.fee_type == "one_time":
                installment_id = fee.installments[0].id
            elif installment_id is None:
                raise BadRequestError("Select an installment for this payment.")
            existing = next(
                (
                    payment
                    for payment in self._where(
                        self._payments_by_id,
                        organization_id=org_id,
                        idempotency_key=payload.idempotency_key,
                    )
                    if payment.organization_id == org_id
                    and payment.idempotency_key == payload.idempotency_key
                ),
                None,
            )
            if existing:
                if (
                    existing.fee_id != fee_id
                    or existing.amount != payload.amount
                    or existing.method != payload.method
                    or existing.payment_date != payload.payment_date
                    or existing.installment_id != installment_id
                    or existing.notes != payload.notes
                ):
                    raise ConflictError("Idempotency key was already used for a different payment request.")
                return self._to_payment_public(existing)
            paid = self._fee_paid_amount(fee.id)
            outstanding = round(fee.amount - paid, 2)
            if payload.amount > outstanding:
                raise BadRequestError("Payment amount cannot exceed the outstanding fee balance.")
            if installment_id:
                installment = next(
                    (item for item in fee.installments if item.id == installment_id),
                    None,
                )
                if installment is None:
                    raise BadRequestError("Installment does not belong to this fee.")
                installment_paid = round(
                    sum(
                        record.amount if record.record_type == "payment" else -record.amount
                        for record in self._where(
                            self._payments_by_id,
                            organization_id=fee.organization_id,
                            fee_id=fee.id,
                        )
                        if record.fee_id == fee.id
                        and record.installment_id == installment.id
                    ),
                    2,
                )
                if payload.amount > round(installment.amount - installment_paid, 2):
                    raise BadRequestError("Payment amount cannot exceed the installment balance.")

            now = datetime.now(timezone.utc)
            payment = PaymentRecord(
                id=str(uuid.uuid4()),
                organization_id=org_id,
                fee_id=fee.id,
                student_id=fee.student_id,
                amount=payload.amount,
                method=payload.method,
                payment_date=payload.payment_date,
                notes=payload.notes,
                installment_id=installment_id,
                receipt_number=f"MTR-{org_id[:6].upper()}-{now:%Y}-{uuid.uuid4().hex.upper()}",
                idempotency_key=payload.idempotency_key,
                recorded_by=user.id,
                created_at=now,
            )
            updated_fee = fee.model_copy(update={"total_paid": round(paid + payload.amount, 2)})
            self._persist_fee_payment(updated_fee, payment)
            return self._to_payment_public(payment)

    def _persist_fee_payment(self, fee: FeeRecord, payment: PaymentRecord) -> None:
        self._fees_by_id[fee.id] = fee
        self._payments_by_id[payment.id] = payment

    def reverse_payment(
        self,
        *,
        payment_id: str,
        org_id: str,
        user: UserRecord,
        payload: PaymentReversalRequest,
    ) -> PaymentPublic:
        with self._fee_lock:
            original = self._get_payment_for_org(payment_id=payment_id, org_id=org_id)
            if original.record_type != "payment":
                raise ConflictError("Only confirmed payments can be reversed.")
            if any(
                record.reverses_payment_id == original.id
                for record in self._where(
                    self._payments_by_id,
                    organization_id=org_id,
                    reverses_payment_id=original.id,
                )
            ):
                raise ConflictError("This payment has already been reversed.")
            fee = self._get_fee_for_org(fee_id=original.fee_id, org_id=org_id)
            now = datetime.now(timezone.utc)
            reversal = PaymentRecord(
                id=str(uuid.uuid4()),
                organization_id=org_id,
                fee_id=fee.id,
                student_id=original.student_id,
                amount=original.amount,
                method=original.method,
                payment_date=now.date(),
                notes=f"Reversal: {payload.reason}",
                installment_id=original.installment_id,
                receipt_number=f"MTR-{org_id[:6].upper()}-{now:%Y}-{uuid.uuid4().hex.upper()}",
                record_type="reversal",
                reverses_payment_id=original.id,
                recorded_by=user.id,
                created_at=now,
            )
            paid = self._fee_paid_amount(fee.id)
            updated_fee = fee.model_copy(update={"total_paid": round(paid - original.amount, 2)})
            self._persist_fee_payment(updated_fee, reversal)
            return self._to_payment_public(reversal)

    def list_payments(
        self,
        *,
        org_id: str,
        student_id: str | None = None,
        fee_id: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        method: str | None = None,
        status_filter: str | None = None,
    ) -> list[PaymentPublic]:
        if student_id:
            self.get_student_public_for_org(student_id=student_id, org_id=org_id)
        if fee_id:
            self._get_fee_for_org(fee_id=fee_id, org_id=org_id)
        records = [
            payment
            for payment in self._where(self._payments_by_id, organization_id=org_id)
            if payment.organization_id == org_id
            and (student_id is None or payment.student_id == student_id)
            and (fee_id is None or payment.fee_id == fee_id)
            and (from_date is None or payment.payment_date >= from_date)
            and (to_date is None or payment.payment_date <= to_date)
            and (method is None or payment.method == method)
        ]
        records.sort(key=lambda payment: (payment.payment_date, payment.created_at), reverse=True)
        result = [self._to_payment_public(payment) for payment in records]
        if status_filter:
            result = [payment for payment in result if payment.status == status_filter]
        return result

    def get_payment_receipt(self, *, payment_id: str, org_id: str) -> tuple[PaymentPublic, FeePublic]:
        payment = self._get_payment_for_org(payment_id=payment_id, org_id=org_id)
        return self._to_payment_public(payment), self.get_fee_public_for_org(fee_id=payment.fee_id, org_id=org_id)

    def get_fee_summary(self, *, org_id: str) -> FeeSummary:
        fees = [
            fee
            for fee in self._where(self._fees_by_id, organization_id=org_id)
            if fee.organization_id == org_id
        ]
        collected = sum(self._fee_paid_amount(fee.id) for fee in fees)
        outstanding = sum(
            max(0, round(fee.amount - self._fee_paid_amount(fee.id), 2))
            for fee in fees
        )
        return FeeSummary(
            collected_revenue=round(collected, 2),
            outstanding_fees=round(outstanding, 2),
        )

    # --- AI-assisted CRM ---

    def create_ai_lead_score(self, record: LeadScoreRecord) -> LeadScoreRecord:
        self.get_lead_for_org(lead_id=record.lead_id, org_id=record.organization_id)
        with self._ai_lock:
            self._ai_scores_by_id[record.id] = record
        return record

    def get_ai_lead_score_for_org(
        self, *, score_id: str, org_id: str
    ) -> LeadScoreRecord:
        record = self._ai_scores_by_id.get(score_id)
        if record is None:
            raise NotFoundError("Lead score not found.")
        if record.organization_id != org_id:
            raise AuthorizationError("You do not have access to this lead score.")
        self.get_lead_for_org(lead_id=record.lead_id, org_id=org_id)
        return record

    def get_retention_student_data(
        self,
        *,
        org_id: str,
        student_ids: list[str],
        from_date: date,
        to_date: date,
    ) -> dict[str, tuple[list[tuple[date, str]], list[PerformancePoint]]]:
        student_id_set = set(student_ids)
        attendance: dict[str, list[tuple[date, str]]] = {
            student_id: [] for student_id in student_ids
        }
        performance: dict[str, list[tuple[datetime, PerformancePoint]]] = {
            student_id: [] for student_id in student_ids
        }
        for entry in self._attendance_entries_by_id.values():
            if (
                entry.organization_id != org_id
                or entry.student_id not in student_id_set
            ):
                continue
            session = self._attendance_sessions_by_id.get(entry.session_id)
            if session and from_date <= session.session_date <= to_date:
                attendance[entry.student_id].append(
                    (session.session_date, entry.status)
                )
        for result in self._test_results_by_id.values():
            if (
                result.organization_id != org_id
                or result.student_id not in student_id_set
            ):
                continue
            test = self._tests_by_id.get(result.test_id)
            if test is None or not from_date <= test.test_date <= to_date:
                continue
            performance[result.student_id].append(
                (
                    result.recorded_at,
                    PerformancePoint(
                        test_id=test.id,
                        test_title=test.title,
                        test_date=test.test_date,
                        marks=result.marks,
                        max_marks=test.max_marks,
                        percentage=result.percentage,
                    ),
                )
            )
        return {
            student_id: (
                sorted(attendance[student_id], reverse=True),
                [
                    point
                    for _, point in sorted(
                        performance[student_id],
                        key=lambda item: (item[1].test_date, item[0]),
                    )[-6:]
                ],
            )
            for student_id in student_ids
        }

    def get_latest_ai_lead_score_for_org(
        self, *, lead_id: str, org_id: str
    ) -> LeadScoreRecord:
        self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        records = [
            record
            for record in self._where(
                self._ai_scores_by_id, organization_id=org_id, lead_id=lead_id
            )
            if record.organization_id == org_id and record.lead_id == lead_id
        ]
        if not records:
            raise NotFoundError("No lead score has been generated.")
        return max(records, key=lambda record: record.created_at)

    def update_ai_lead_score(self, record: LeadScoreRecord) -> LeadScoreRecord:
        self.get_ai_lead_score_for_org(
            score_id=record.id, org_id=record.organization_id
        )
        with self._ai_lock:
            self._ai_scores_by_id[record.id] = record
        return record

    def create_ai_draft(self, record: AIDraftRecord) -> AIDraftRecord:
        if record.lead_id:
            self.get_lead_for_org(lead_id=record.lead_id, org_id=record.organization_id)
        if record.student_id:
            student = self.get_student_public_for_org(
                student_id=record.student_id, org_id=record.organization_id
            )
            if record.fee_id:
                fee = self._get_fee_for_org(
                    fee_id=record.fee_id, org_id=record.organization_id
                )
                if fee.student_id != student.id:
                    raise AuthorizationError("Fee does not belong to this student.")
        with self._ai_lock:
            self._ai_drafts_by_id[record.id] = record
        return record

    def get_ai_draft_for_org(self, *, draft_id: str, org_id: str) -> AIDraftRecord:
        record = self._ai_drafts_by_id.get(draft_id)
        if record is None:
            raise NotFoundError("AI email draft not found.")
        if record.organization_id != org_id:
            raise AuthorizationError("You do not have access to this email draft.")
        return record

    def list_ai_drafts_for_org(
        self,
        *,
        org_id: str,
        lead_id: str | None = None,
        student_id: str | None = None,
        status_filter: str | None = None,
        limit: int = 50,
    ) -> list[AIDraftRecord]:
        if lead_id:
            self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        if student_id:
            self.get_student_public_for_org(student_id=student_id, org_id=org_id)
        records = [
            record
            for record in self._ai_drafts_by_id.values()
            if record.organization_id == org_id
            and (lead_id is None or record.lead_id == lead_id)
            and (student_id is None or record.student_id == student_id)
            and (status_filter is None or record.status == status_filter)
        ]
        records.sort(key=lambda record: record.created_at, reverse=True)
        return records[:limit]

    def update_ai_draft(self, record: AIDraftRecord) -> AIDraftRecord:
        self.get_ai_draft_for_org(draft_id=record.id, org_id=record.organization_id)
        with self._ai_lock:
            self._ai_drafts_by_id[record.id] = record
        return record

    def claim_ai_draft_for_sending(
        self, *, draft_id: str, org_id: str
    ) -> AIDraftRecord:
        with self._ai_lock:
            record = self.get_ai_draft_for_org(draft_id=draft_id, org_id=org_id)
            if record.status != "approved":
                raise ConflictError("Only an approved email draft can be sent.")
            claimed = record.model_copy(update={"status": "sending"})
            self._ai_drafts_by_id[record.id] = claimed
            return claimed

    def create_ai_retention_insight(
        self, record: RetentionInsightRecord
    ) -> RetentionInsightRecord:
        self.get_student_public_for_org(
            student_id=record.student_id, org_id=record.organization_id
        )
        with self._ai_lock:
            self._ai_retention_insights_by_id[record.id] = record
        return record

    def get_ai_retention_insight_for_org(
        self, *, insight_id: str, org_id: str
    ) -> RetentionInsightRecord:
        record = self._ai_retention_insights_by_id.get(insight_id)
        if record is None:
            raise NotFoundError("Retention insight not found.")
        if record.organization_id != org_id:
            raise AuthorizationError("You do not have access to this retention insight.")
        self.get_student_public_for_org(student_id=record.student_id, org_id=org_id)
        return record

    def update_ai_retention_insight(
        self, record: RetentionInsightRecord
    ) -> RetentionInsightRecord:
        self.get_ai_retention_insight_for_org(
            insight_id=record.id, org_id=record.organization_id
        )
        with self._ai_lock:
            self._ai_retention_insights_by_id[record.id] = record
        return record

    def list_ai_retention_insights_for_org(
        self, *, org_id: str, limit: int = 100
    ) -> list[RetentionInsightRecord]:
        records = [
            record
            for record in self._ai_retention_insights_by_id.values()
            if record.organization_id == org_id
        ]
        records.sort(key=lambda record: record.generated_at, reverse=True)
        return records[:limit]

    def record_ai_usage(self, record: AIUsageRecord) -> AIUsageRecord:
        with self._ai_lock:
            self._ai_usage_by_id[record.id] = record
        return record

    def create_agent_session(
        self,
        *,
        session_id: str,
        org_id: str,
        user_id: str,
        title: str,
    ) -> AgentSessionRecord:
        now = datetime.now(timezone.utc)
        record = AgentSessionRecord(
            id=session_id,
            organization_id=org_id,
            user_id=user_id,
            title=title,
            created_at=now,
            updated_at=now,
        )
        self._agent_sessions_by_id[session_id] = record
        return record

    def get_agent_session(
        self,
        *,
        session_id: str,
        org_id: str,
        user_id: str,
    ) -> AgentSessionRecord | None:
        record = self._agent_sessions_by_id.get(session_id)
        if record and record.organization_id == org_id and record.user_id == user_id:
            return record
        return None

    def list_agent_sessions(
        self,
        *,
        org_id: str,
        user_id: str,
        limit: int = 50,
    ) -> list[AgentSessionRecord]:
        records = [
            record
            for record in self._where(
                self._agent_sessions_by_id, organization_id=org_id, user_id=user_id
            )
            if record.organization_id == org_id and record.user_id == user_id
        ]
        return sorted(records, key=lambda item: item.updated_at, reverse=True)[:limit]

    def agent_session_ids_with_messages(self, *, org_id: str, user_id: str) -> set[str]:
        """IDs of this user's sessions that contain at least one message."""
        return {
            message.session_id
            for message in self._where(
                self._agent_messages_by_id, organization_id=org_id, user_id=user_id
            )
        }

    def update_agent_session(
        self,
        *,
        session_id: str,
        title: str | None = None,
    ) -> AgentSessionRecord:
        record = self._agent_sessions_by_id[session_id]
        updated = record.model_copy(
            update={
                "title": title if title is not None else record.title,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self._agent_sessions_by_id[session_id] = updated
        return updated

    def delete_agent_session(
        self,
        *,
        session_id: str,
        org_id: str,
        user_id: str,
    ) -> bool:
        record = self.get_agent_session(
            session_id=session_id,
            org_id=org_id,
            user_id=user_id,
        )
        if record is None:
            return False
        del self._agent_sessions_by_id[session_id]
        for message in self._where(self._agent_messages_by_id, session_id=session_id):
            if message.session_id == session_id:
                del self._agent_messages_by_id[message.id]
        return True

    def append_agent_message(
        self,
        *,
        session_id: str,
        org_id: str,
        user_id: str,
        role: str,
        text: str,
    ) -> AgentMessageRecord:
        record = AgentMessageRecord(
            id=str(uuid.uuid4()),
            session_id=session_id,
            organization_id=org_id,
            user_id=user_id,
            role=role,
            text=text,
            created_at=datetime.now(timezone.utc),
        )
        self._agent_messages_by_id[record.id] = record
        self.update_agent_session(session_id=session_id)
        return record

    def list_agent_messages(
        self,
        *,
        session_id: str,
        org_id: str,
        user_id: str,
        limit: int = 200,
    ) -> list[AgentMessageRecord]:
        if self.get_agent_session(
            session_id=session_id,
            org_id=org_id,
            user_id=user_id,
        ) is None:
            return []
        records = [
            message
            for message in self._where(self._agent_messages_by_id, session_id=session_id)
            if message.session_id == session_id
        ]
        return sorted(records, key=lambda item: item.created_at)[-limit:]

    # --- Dashboard analytics and reports ---

    def _analytics_records(
        self,
        records: Any,
        *,
        org_id: str,
        date_field: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> list[Any]:
        result = []
        organization = self._orgs_by_id.get(org_id)
        organization_timezone = timezone.utc
        if organization is not None:
            try:
                configured_timezone = ZoneInfo(organization.settings.timezone)
                if str(configured_timezone) == "UTC":
                    organization_timezone = datetime.now().astimezone().tzinfo or timezone.utc
                else:
                    organization_timezone = configured_timezone
            except Exception:
                organization_timezone = timezone.utc
        for record in records.values():
            if record.organization_id != org_id:
                continue
            value = getattr(record, date_field) if date_field else None
            if value is not None:
                if isinstance(value, datetime):
                    if value.tzinfo is not None:
                        record_date = value.astimezone(organization_timezone).date()
                    else:
                        record_date = value.date()
                else:
                    record_date = value
                if from_date and record_date < from_date:
                    continue
                if to_date and record_date > to_date:
                    continue
            result.append(record)
        return result

    def _attendance_entries_for_sessions(
        self, *, org_id: str, session_ids: set[str]
    ) -> list[AttendanceEntryRecord]:
        if not session_ids:
            return []
        return [
            entry
            for entry in self._analytics_records(
                self._attendance_entries_by_id, org_id=org_id
            )
            if entry.session_id in session_ids
        ]

    def _payments_for_fees(
        self,
        *,
        org_id: str,
        fee_ids: set[str],
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> list[PaymentRecord]:
        if not fee_ids:
            return []
        return [
            payment
            for payment in self._analytics_records(
                self._payments_by_id,
                org_id=org_id,
                date_field="payment_date" if from_date or to_date else None,
                from_date=from_date,
                to_date=to_date,
            )
            if payment.fee_id in fee_ids
        ]

    def _test_results_for_tests(
        self, *, org_id: str, test_ids: set[str]
    ) -> list[TestResultRecord]:
        if not test_ids:
            return []
        return [
            result
            for result in self._analytics_records(
                self._test_results_by_id, org_id=org_id
            )
            if result.test_id in test_ids
        ]

    @staticmethod
    def _net_payment_amount(payments: list[PaymentRecord]) -> float:
        return round(
            sum(
                payment.amount if payment.record_type == "payment" else -payment.amount
                for payment in payments
            ),
            2,
        )

    def _aggregate_fee_payment_totals(
        self, *, org_id: str, from_date: date | None = None, to_date: date | None = None
    ) -> dict[str, float]:
        payments = self._analytics_records(
            self._payments_by_id,
            org_id=org_id,
            date_field="payment_date" if from_date or to_date else None,
            from_date=from_date,
            to_date=to_date,
        )
        totals: dict[str, float] = {}
        for payment in payments:
            amount = payment.amount if payment.record_type == "payment" else -payment.amount
            totals[payment.fee_id] = round(totals.get(payment.fee_id, 0) + amount, 2)
        return totals

    def _reversed_payment_ids(self, *, org_id: str, fee_ids: set[str]) -> set[str]:
        return {
            payment.reverses_payment_id
            for payment in self._analytics_records(self._payments_by_id, org_id=org_id)
            if payment.fee_id in fee_ids
            and payment.record_type == "reversal"
            and payment.reverses_payment_id
        }

    def get_dashboard_analytics(
        self,
        *,
        org_id: str,
        from_date: date | None = None,
        to_date: date | None = None,
        as_of: date | None = None,
    ) -> DashboardAnalytics:
        as_of = as_of or date.today()
        leads = self._analytics_records(
            self._leads_by_id,
            org_id=org_id,
            date_field="created_at",
            from_date=from_date,
            to_date=to_date,
        )
        students = self._analytics_records(self._students_by_id, org_id=org_id)
        active_students = sum(student.lifecycle_status == "Active" for student in students)
        enrolled = sum(lead.stage == "Enrolled" for lead in leads)
        conversion = round(enrolled * 100 / len(leads), 2) if leads else 0

        trial_start = max(as_of, from_date) if from_date else as_of
        trials = [
            trial
            for trial in self._analytics_records(
                self._trials_by_id,
                org_id=org_id,
                date_field="scheduled_date",
                from_date=trial_start,
                to_date=to_date,
            )
            if trial.status == "Scheduled"
        ]
        trials.sort(key=lambda trial: (trial.scheduled_date, trial.scheduled_time))
        upcoming_trials = []
        upcoming_lead_ids = {trial.lead_id for trial in trials[:10]}
        upcoming_leads = {
            lead.id: lead
            for lead in self._analytics_records(self._leads_by_id, org_id=org_id)
            if lead.id in upcoming_lead_ids
        }
        for trial in trials[:10]:
            lead = upcoming_leads.get(trial.lead_id)
            upcoming_trials.append(
                UpcomingTrial(
                    id=trial.id,
                    student_name=lead.student_name if lead else "Unknown student",
                    scheduled_date=trial.scheduled_date,
                    scheduled_time=trial.scheduled_time,
                    subject=trial.subject,
                    batch=trial.batch,
                    assigned_tutor=trial.assigned_tutor,
                )
            )

        fees = self._analytics_records(self._fees_by_id, org_id=org_id)
        payments_by_fee = self._aggregate_fee_payment_totals(org_id=org_id)
        outstanding = sum(
            max(0, round(fee.amount - payments_by_fee.get(fee.id, 0), 2))
            for fee in fees
        )
        period_payment_totals = (
            payments_by_fee
            if from_date is None and to_date is None
            else self._aggregate_fee_payment_totals(
                org_id=org_id,
                from_date=from_date,
                to_date=to_date,
            )
        )
        collected = round(
            sum(period_payment_totals.values()),
            2,
        )

        sessions = self._analytics_records(
            self._attendance_sessions_by_id,
            org_id=org_id,
            date_field="session_date",
            from_date=from_date,
            to_date=to_date,
        )
        session_ids = {session.id for session in sessions}
        entries = self._attendance_entries_for_sessions(
            org_id=org_id, session_ids=session_ids
        )
        present = sum(entry.status == "Present" for entry in entries)
        late = sum(entry.status == "Late" for entry in entries)
        absent = sum(entry.status == "Absent" for entry in entries)
        attendance = AttendanceOverview(
            sessions=len(sessions),
            marked_entries=len(entries),
            present_count=present,
            late_count=late,
            absent_count=absent,
            attendance_percentage=round((present + late) * 100 / len(entries), 2)
            if entries
            else 0,
        )

        activities = self._analytics_records(
            self._activities_by_id,
            org_id=org_id,
            date_field="created_at",
            from_date=from_date,
            to_date=to_date,
        )
        activities.sort(key=lambda activity: activity.created_at, reverse=True)
        return DashboardAnalytics(
            from_date=from_date,
            to_date=to_date,
            active_students=active_students,
            new_inquiries=len(leads),
            enrolled_leads=enrolled,
            admission_conversion_rate=conversion,
            admission_conversion_numerator=enrolled,
            admission_conversion_denominator=len(leads),
            upcoming_trials=upcoming_trials,
            upcoming_trial_count=len(trials),
            outstanding_fees=round(outstanding, 2),
            collected_revenue=collected,
            attendance=attendance,
            recent_activities=[
                ActivityPublic.model_validate(activity.model_dump())
                for activity in activities[:10]
            ],
        )

    def _lead_source_aggregates(
        self,
        *,
        org_id: str,
        from_date: date | None,
        to_date: date | None,
        subject: str | None,
        preferred_batch: str | None,
        batch_lead_ids: set[str] | None,
        lead_source: LeadSource | None,
    ) -> dict[str, tuple[int, int]]:
        leads = self._analytics_records(
            self._leads_by_id,
            org_id=org_id,
            date_field="created_at",
            from_date=from_date,
            to_date=to_date,
        )
        totals: dict[str, tuple[int, int]] = {}
        for lead in leads:
            if subject and lead.subject.casefold() != subject.casefold():
                continue
            if (
                preferred_batch
                and lead.preferred_batch != preferred_batch
                and lead.id not in (batch_lead_ids or set())
            ):
                continue
            if lead_source and lead.source != lead_source:
                continue
            count, enrolled = totals.get(lead.source, (0, 0))
            totals[lead.source] = (count + 1, enrolled + int(lead.stage == "Enrolled"))
        return totals

    def get_analytics_report(
        self,
        *,
        org_id: str,
        report_type: AnalyticsReportType,
        from_date: date | None = None,
        to_date: date | None = None,
        batch_id: str | None = None,
        subject: str | None = None,
        lead_source: LeadSource | None = None,
    ) -> AnalyticsReport:
        if from_date and to_date and from_date > to_date:
            raise BadRequestError("from_date cannot be after to_date.")
        batch = (
            self.get_batch_for_org(batch_id=batch_id, org_id=org_id)
            if batch_id
            else None
        )
        filters = {
            "batch_id": batch_id,
            "subject": subject,
            "lead_source": lead_source,
        }
        batch_lead_ids = None
        if batch:
            assigned_student_ids = set(self._batch_student_ids.get(batch.id, set()))
            batch_lead_ids = {
                student.lead_id
                for student in self._analytics_records(
                    self._students_by_id, org_id=org_id
                )
                if student.id in assigned_student_ids or student.batch == batch.name
            }
        students_by_id: dict[str, StudentRecord] = {}
        leads_by_id: dict[str, LeadRecord] = {}
        assigned_student_ids = (
            set(self._batch_student_ids.get(batch.id, set())) if batch else set()
        )

        def student_matches(student_id: str) -> bool:
            student = students_by_id.get(student_id)
            if student is None:
                return False
            if subject and student.subject.casefold() != subject.casefold():
                return False
            if batch and (
                student.id not in assigned_student_ids
                and student.batch != batch.name
            ):
                return False
            if lead_source:
                lead = leads_by_id.get(student.lead_id)
                if lead is None or lead.source != lead_source:
                    return False
            return True

        if report_type == "lead_sources":
            totals = self._lead_source_aggregates(
                org_id=org_id,
                from_date=from_date,
                to_date=to_date,
                subject=subject,
                preferred_batch=batch.name if batch else None,
                batch_lead_ids=batch_lead_ids,
                lead_source=lead_source,
            )
            source_names = ("website", "referral", "walk_in", "social_media", "phone", "other")
            rows = []
            for source_name in source_names:
                count, converted = totals.get(source_name, (0, 0))
                rows.append(
                    {
                        "lead_source": source_name,
                        "lead_count": count,
                        "enrolled_count": converted,
                        "conversion_rate": round(converted * 100 / count, 2)
                        if count
                        else 0,
                    }
                )
            total_leads = sum(count for count, _ in totals.values())
            total_enrolled = sum(enrolled for _, enrolled in totals.values())
            return AnalyticsReport(
                report_type=report_type,
                from_date=from_date,
                to_date=to_date,
                filters=filters,
                description="Conversion by lead source for leads created in the selected range. Numerator: leads currently Enrolled; denominator: all matching leads created in range.",
                metrics={
                    "lead_count": total_leads,
                    "enrolled_count": total_enrolled,
                    "conversion_rate": round(total_enrolled * 100 / total_leads, 2)
                    if total_leads
                    else 0,
                },
                columns=["lead_source", "lead_count", "enrolled_count", "conversion_rate"],
                rows=rows,
                chart_rows=[
                    {
                        "label": row["lead_source"],
                        "value": row["lead_count"],
                        "conversion_rate": row["conversion_rate"],
                    }
                    for row in rows
                ],
            )

        students_by_id = {
            student.id: student
            for student in self._analytics_records(self._students_by_id, org_id=org_id)
        }
        leads_by_id = {
            lead.id: lead
            for lead in self._analytics_records(self._leads_by_id, org_id=org_id)
        }
        batches_by_id = {
            batch_record.id: batch_record
            for batch_record in self._analytics_records(self._batches_by_id, org_id=org_id)
        }

        if report_type == "fees":
            fees = self._analytics_records(self._fees_by_id, org_id=org_id)
            scoped_fee_ids = {
                fee.id
                for fee in fees
                if student_matches(fee.student_id)
            }
            payments = self._payments_for_fees(
                org_id=org_id,
                fee_ids=scoped_fee_ids,
                from_date=from_date,
                to_date=to_date,
            )
            payments.sort(key=lambda payment: (payment.payment_date, payment.created_at))
            balance_by_fee = self._aggregate_fee_payment_totals(org_id=org_id)
            outstanding = sum(
                max(0, round(fee.amount - balance_by_fee.get(fee.id, 0), 2))
                for fee in fees
                if fee.id in scoped_fee_ids
            )
            reversed_payment_ids = self._reversed_payment_ids(
                org_id=org_id, fee_ids=scoped_fee_ids
            )
            fees_by_id = {fee.id: fee for fee in fees}
            rows = []
            for payment in payments:
                fee = fees_by_id.get(payment.fee_id)
                student = students_by_id.get(payment.student_id)
                rows.append(
                    {
                        "payment_date": payment.payment_date.isoformat(),
                        "student_name": student.student_name if student else "Unknown student",
                        "fee_title": fee.title if fee else "Unknown fee",
                        "method": payment.method,
                        "record_type": payment.record_type,
                        "amount": payment.amount,
                        "net_amount": payment.amount
                        if payment.record_type == "payment"
                        else -payment.amount,
                        "status": "reversed"
                        if payment.id in reversed_payment_ids
                        or payment.record_type == "reversal"
                        else "confirmed",
                        "receipt_number": payment.receipt_number,
                    }
                )
            collected = round(sum(row["net_amount"] for row in rows), 2)
            method_totals: dict[str, float] = {}
            for row in rows:
                method_totals[row["method"]] = round(
                    method_totals.get(row["method"], 0) + row["net_amount"], 2
                )
            return AnalyticsReport(
                report_type=report_type,
                from_date=from_date,
                to_date=to_date,
                filters=filters,
                description="External payments and reversals by payment date; outstanding balance is the current balance of matching fees.",
                metrics={
                    "collected_revenue": collected,
                    "outstanding_fees": round(outstanding, 2),
                    "payment_records": sum(payment.record_type == "payment" for payment in payments),
                    "reversal_records": sum(payment.record_type == "reversal" for payment in payments),
                },
                columns=[
                    "payment_date",
                    "student_name",
                    "fee_title",
                    "method",
                    "record_type",
                    "amount",
                    "net_amount",
                    "status",
                    "receipt_number",
                ],
                rows=rows,
                chart_rows=[
                    {"label": method, "value": amount}
                    for method, amount in sorted(method_totals.items())
                ],
            )

        if report_type == "attendance":
            sessions = self._analytics_records(
                self._attendance_sessions_by_id,
                org_id=org_id,
                date_field="session_date",
                from_date=from_date,
                to_date=to_date,
            )
            sessions = [
                session
                for session in sessions
                if (not batch or session.batch_id == batch.id)
                and (
                    not subject
                    or (
                        batches_by_id.get(session.batch_id) is not None
                        and batches_by_id[session.batch_id].subject.casefold() == subject.casefold()
                    )
                )
            ]
            session_ids = {session.id for session in sessions}
            entries = [
                entry
                for entry in self._attendance_entries_for_sessions(
                    org_id=org_id, session_ids=session_ids
                )
                if student_matches(entry.student_id)
            ]
            entries_by_session: dict[str, list[AttendanceEntryRecord]] = {}
            for entry in entries:
                entries_by_session.setdefault(entry.session_id, []).append(entry)
            rows = []
            for session in sorted(sessions, key=lambda item: (item.session_date, item.created_at)):
                batch_record = batches_by_id.get(session.batch_id)
                session_entries = entries_by_session.get(session.id, [])
                present_count = sum(entry.status == "Present" for entry in session_entries)
                late_count = sum(entry.status == "Late" for entry in session_entries)
                absent_count = sum(entry.status == "Absent" for entry in session_entries)
                rows.append(
                    {
                        "session_date": session.session_date.isoformat(),
                        "batch": batch_record.name if batch_record else "Unknown batch",
                        "subject": batch_record.subject if batch_record else "",
                        "topic": session.topic or "",
                        "marked_entries": len(session_entries),
                        "present_count": present_count,
                        "late_count": late_count,
                        "absent_count": absent_count,
                        "attendance_percentage": round(
                            (present_count + late_count) * 100 / len(session_entries), 2
                        )
                        if session_entries
                        else 0,
                    }
                )
            present = sum(row["present_count"] for row in rows)
            late = sum(row["late_count"] for row in rows)
            absent = sum(row["absent_count"] for row in rows)
            marked = present + late + absent
            return AnalyticsReport(
                report_type=report_type,
                from_date=from_date,
                to_date=to_date,
                filters=filters,
                description="Attendance per batch session; Present and Late count as attended. Empty sessions contribute zero marked entries.",
                metrics={
                    "session_count": len(sessions),
                    "marked_entries": marked,
                    "present_count": present,
                    "late_count": late,
                    "absent_count": absent,
                    "attendance_percentage": round((present + late) * 100 / marked, 2)
                    if marked
                    else 0,
                },
                columns=[
                    "session_date",
                    "batch",
                    "subject",
                    "topic",
                    "marked_entries",
                    "present_count",
                    "late_count",
                    "absent_count",
                    "attendance_percentage",
                ],
                rows=rows,
                chart_rows=[
                    {
                        "label": f"{row['session_date']} · {row['batch']}",
                        "value": row["attendance_percentage"],
                    }
                    for row in rows
                ],
            )

        tests = self._analytics_records(
            self._tests_by_id,
            org_id=org_id,
            date_field="test_date",
            from_date=from_date,
            to_date=to_date,
        )
        tests = [
            test
            for test in tests
            if (not batch or test.batch_id == batch.id)
            and (
                not subject
                or (
                    batches_by_id.get(test.batch_id) is not None
                    and batches_by_id[test.batch_id].subject.casefold() == subject.casefold()
                )
            )
        ]
        test_by_id = {test.id: test for test in tests}
        results = [
            result
            for result in self._test_results_for_tests(
                org_id=org_id, test_ids=set(test_by_id)
            )
            if student_matches(result.student_id)
        ]
        results_by_test: dict[str, list[TestResultRecord]] = {}
        for result in results:
            results_by_test.setdefault(result.test_id, []).append(result)
        rows = []
        for test in sorted(tests, key=lambda item: (item.test_date, item.created_at)):
            test_results = results_by_test.get(test.id, [])
            batch_record = batches_by_id.get(test.batch_id)
            rows.append(
                {
                    "test_date": test.test_date.isoformat(),
                    "test_title": test.title,
                    "batch": batch_record.name if batch_record else "Unknown batch",
                    "subject": batch_record.subject if batch_record else "",
                    "result_count": len(test_results),
                    "average_percentage": round(
                        sum(result.percentage for result in test_results) / len(test_results), 2
                    )
                    if test_results
                    else 0,
                }
            )
        result_count = len(results)
        average = round(sum(result.percentage for result in results) / result_count, 2) if results else 0
        return AnalyticsReport(
            report_type=report_type,
            from_date=from_date,
            to_date=to_date,
            filters=filters,
            description="Average test percentage by assigned test date. Tests with no matching results are shown with a zero average.",
            metrics={
                "test_count": len(tests),
                "result_count": result_count,
                "average_percentage": average,
            },
            columns=[
                "test_date",
                "test_title",
                "batch",
                "subject",
                "result_count",
                "average_percentage",
            ],
            rows=rows,
            chart_rows=[
                {"label": row["test_title"], "value": row["average_percentage"]}
                for row in rows
            ],
        )


def _create_store() -> InMemoryStore:
    from app.core.config import get_settings

    settings = get_settings()
    if settings.testing:
        return InMemoryStore()
    if not settings.mongodb_url:
        raise RuntimeError("MONGODB_URL must be configured outside tests.")
    from app.repositories.mongo_store import MongoStore

    return MongoStore(
        mongodb_url=settings.mongodb_url,
        database_name=settings.mongodb_database,
    )


store = _create_store()
