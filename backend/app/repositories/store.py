from datetime import date, datetime, timezone
import math
import re
import uuid

from app.core.exceptions import (
    AuthorizationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.schemas.activity import ActivityCreateRequest, ActivityRecord
from app.schemas.auth import UserRecord
from app.schemas.contact import (
    ContactCreateRequest,
    ContactPublic,
    ContactRecord,
    ContactUpdateRequest,
)
from app.schemas.lead import (
    ALLOWED_STAGE_TRANSITIONS,
    LeadCreateRequest,
    LeadPublic,
    LeadRecord,
    LeadStageTransitionRequest,
    LeadUpdateRequest,
)
from app.schemas.organization import OrganizationRecord, OrganizationSettings
from app.schemas.student import ConvertLeadRequest, StudentPublic, StudentRecord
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
            for lead in self._leads_by_id.values()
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
            for c in self._contacts_by_id.values()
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
        if "student_names" in updates and updates["student_names"] is not None:
            updates["student_names"] = list(dict.fromkeys(updates["student_names"]))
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
        )

    def create_lead(
        self, *, org_id: str, user: UserRecord, payload: LeadCreateRequest
    ) -> LeadPublic:
        contact = self.get_contact_for_org(contact_id=payload.contact_id, org_id=org_id)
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

    def list_leads(
        self,
        *,
        org_id: str,
        search: str | None = None,
        stage: str | None = None,
        source: str | None = None,
        contact_id: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[list[LeadPublic], int, int]:
        records = [
            lead for lead in self._leads_by_id.values() if lead.organization_id == org_id
        ]
        if stage:
            records = [lead for lead in records if lead.stage == stage]
        if source:
            records = [lead for lead in records if lead.source == source]
        if contact_id:
            records = [lead for lead in records if lead.contact_id == contact_id]

        if search and search.strip():
            q = search.strip().lower()
            filtered = []
            for lead in records:
                contact = self._contacts_by_id.get(lead.contact_id)
                parent_match = contact is not None and (
                    q in contact.parent_name.lower() or q in contact.phone.lower()
                )
                if (
                    q in lead.student_name.lower()
                    or q in lead.grade.lower()
                    or q in lead.subject.lower()
                    or parent_match
                ):
                    filtered.append(lead)
            records = filtered

        records.sort(key=lambda lead: lead.created_at, reverse=True)
        paged, total, total_pages = _paginate(records, page, limit)
        return [self._to_lead_public(lead) for lead in paged], total, total_pages

    def update_lead(
        self, *, lead_id: str, org_id: str, payload: LeadUpdateRequest
    ) -> LeadPublic:
        lead = self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        updates = payload.model_dump(exclude_unset=True)
        if "contact_id" in updates and updates["contact_id"] is not None:
            self.get_contact_for_org(contact_id=updates["contact_id"], org_id=org_id)

        updated = lead.model_copy(
            update={**updates, "updated_at": datetime.now(timezone.utc)}
        )
        self._leads_by_id[lead_id] = updated
        return self._to_lead_public(updated)

    def delete_lead(self, *, lead_id: str, org_id: str) -> None:
        self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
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
            for a in self._activities_by_id.values()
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
            for a in self._activities_by_id.values()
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
        for existing in self._trials_by_id.values():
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
            t for t in self._trials_by_id.values() if t.organization_id == org_id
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
        updated = trial.model_copy(
            update={
                "status": payload.status,
                "attendance": payload.attendance,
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
                f"Status: {payload.status}, Attended: {'Yes' if payload.attendance else 'No'}."
                f"{follow_up_note}"
            ),
            metadata={
                "trial_id": trial.id,
                "status": payload.status,
                "outcome": payload.outcome,
                "attendance": payload.attendance,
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
    ) -> list[StudentPublic]:
        records = [
            s for s in self._students_by_id.values() if s.organization_id == org_id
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


store = InMemoryStore()
