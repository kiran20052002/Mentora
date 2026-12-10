from datetime import datetime, time, timezone
import logging
import uuid
from zoneinfo import ZoneInfo

from kombu.exceptions import OperationalError as KombuOperationalError
from redis.exceptions import RedisError

from app.core.exceptions import BadRequestError
from app.repositories.store import InMemoryStore, store
from app.schemas.notifications import FeeReminderCreateRequest, ReminderRecord
from app.services.job_tasks import send_fee_reminder, send_trial_follow_up

logger = logging.getLogger(__name__)


def _enqueue(reminder: ReminderRecord) -> None:
    task = send_fee_reminder if reminder.kind == "fee" else send_trial_follow_up
    try:
        task.apply_async(args=[reminder.id], eta=reminder.scheduled_at)
    except (KombuOperationalError, RedisError, RuntimeError) as exc:
        logger.warning(
            "Reminder %s was persisted but could not be queued: %s",
            reminder.id,
            type(exc).__name__,
        )


def schedule_fee_reminder(
    *,
    payload: FeeReminderCreateRequest,
    org_id: str,
    user_id: str,
    data_store: InMemoryStore = store,
) -> ReminderRecord:
    if payload.scheduled_at.tzinfo is None or payload.scheduled_at.utcoffset() is None:
        raise BadRequestError("scheduled_at must include a timezone.")
    scheduled_at = payload.scheduled_at.astimezone(timezone.utc)
    if scheduled_at <= datetime.now(timezone.utc):
        raise BadRequestError("scheduled_at must be in the future.")

    fee = data_store.get_fee_public_for_org(fee_id=payload.fee_id, org_id=org_id)
    if fee.status == "paid" or fee.outstanding_amount <= 0:
        raise BadRequestError("Settled fees cannot be scheduled for reminders.")
    student = data_store.get_student_public_for_org(
        student_id=fee.student_id, org_id=org_id
    )
    if student.lifecycle_status != "Active":
        raise BadRequestError("Only active students can receive fee reminders.")
    contact = data_store.get_contact_for_org(
        contact_id=student.contact_id, org_id=org_id
    )
    if not contact.email:
        raise BadRequestError("The student's contact must have an email address.")

    idempotency_key = f"fee:{fee.id}:{scheduled_at.isoformat()}"
    now = datetime.now(timezone.utc)
    reminder = data_store.save_reminder(
        ReminderRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            user_id=user_id,
            kind="fee",
            fee_id=fee.id,
            scheduled_at=scheduled_at,
            idempotency_key=idempotency_key,
            created_at=now,
            updated_at=now,
        )
    )
    if reminder.status == "pending":
        _enqueue(reminder)
    return reminder


def schedule_trial_followup(
    *,
    trial_id: str,
    org_id: str,
    user_id: str,
    data_store: InMemoryStore = store,
) -> ReminderRecord | None:
    trial = data_store.get_trial_for_org(trial_id=trial_id, org_id=org_id)
    if (
        trial.status != "Completed"
        or trial.outcome == "enrolled"
        or trial.follow_up_date is None
    ):
        return None

    organization = data_store.get_organization_by_id(org_id)
    if organization is None:
        return None
    try:
        local_zone = ZoneInfo(organization.settings.timezone)
    except Exception as exc:
        raise BadRequestError("Organization timezone is invalid.") from exc
    local_send_at = datetime.combine(
        trial.follow_up_date, time(hour=9), tzinfo=local_zone
    )
    scheduled_at = local_send_at.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    idempotency_key = f"trial:{trial.id}:{trial.follow_up_date.isoformat()}"
    data_store.cancel_trial_followups(
        org_id=org_id,
        lead_id=trial.lead_id,
        except_key=idempotency_key,
    )
    reminder = data_store.save_reminder(
        ReminderRecord(
            id=str(uuid.uuid4()),
            organization_id=org_id,
            user_id=user_id,
            kind="trial",
            trial_id=trial.id,
            scheduled_at=scheduled_at,
            idempotency_key=idempotency_key,
            created_at=now,
            updated_at=now,
        )
    )
    if reminder.status == "pending":
        _enqueue(reminder)
    return reminder
