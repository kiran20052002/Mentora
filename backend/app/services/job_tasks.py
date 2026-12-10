from datetime import date, datetime, timedelta, timezone
import logging
import uuid

from app.core.exceptions import NotFoundError
from app.repositories.store import store
from app.schemas.notifications import EmailDeliveryRecord, ReminderRecord
from app.services.email_service import EmailDeliveryError, EmailService
from app.services.email_templates import fee_reminder, trial_follow_up
from app.services.jobs import celery_app
from app.services.notifications import create_user_notification

logger = logging.getLogger("mentora.jobs")


def _update_reminder(
    reminder: ReminderRecord, *, status: str, error_code: str | None = None,
    provider_message_id: str | None = None,
) -> ReminderRecord:
    updated = reminder.model_copy(
        update={
            "status": status,
            "error_code": error_code,
            "provider_message_id": provider_message_id,
            "locked_until": None,
            "updated_at": datetime.now(timezone.utc),
        }
    )
    return store.update_reminder(updated)


def _skip_reminder(reminder: ReminderRecord, reason: str) -> None:
    _update_reminder(reminder, status="skipped", error_code=reason)
    logger.info(
        "Reminder skipped",
        extra={"organization_id": reminder.organization_id, "reminder_id": reminder.id},
    )


def _email_context(reminder: ReminderRecord) -> tuple[str, str, str, str, str]:
    if reminder.kind == "fee":
        if not reminder.fee_id:
            raise NotFoundError("Reminder fee not found.")
        fee = store.get_fee_public_for_org(
            fee_id=reminder.fee_id, org_id=reminder.organization_id
        )
        if fee.status == "paid" or fee.outstanding_amount <= 0:
            raise NotFoundError("Fee is settled.")
        student = store.get_student_public_for_org(
            student_id=fee.student_id, org_id=reminder.organization_id
        )
        if student.lifecycle_status != "Active":
            raise NotFoundError("Student is not eligible for reminders.")
        contact = store.get_contact_for_org(
            contact_id=student.contact_id, org_id=reminder.organization_id
        )
        if not contact.email:
            raise NotFoundError("Student contact has no email address.")
        org = store.get_organization_by_id(reminder.organization_id)
        if org is None:
            raise NotFoundError("Organization not found.")
        subject, body = fee_reminder(
            student_name=student.student_name,
            fee_title=fee.title,
            amount=fee.outstanding_amount,
            currency=org.settings.currency,
        )
        return contact.email, subject, body, "fee_reminder", f"/fees"

    if not reminder.trial_id:
        raise NotFoundError("Reminder trial not found.")
    trial = store.get_trial_for_org(
        trial_id=reminder.trial_id, org_id=reminder.organization_id
    )
    if trial.status != "Completed" or trial.outcome == "enrolled":
        raise NotFoundError("Trial is no longer eligible for follow-up.")
    if any(
        student.lead_id == trial.lead_id
        for student in store.list_students(org_id=reminder.organization_id)
    ):
        raise NotFoundError("Lead has enrolled.")
    lead = store.get_lead_for_org(
        lead_id=trial.lead_id, org_id=reminder.organization_id
    )
    contact = store.get_contact_for_org(
        contact_id=lead.contact_id, org_id=reminder.organization_id
    )
    if not contact.email:
        raise NotFoundError("Lead contact has no email address.")
    org = store.get_organization_by_id(reminder.organization_id)
    if org is None:
        raise NotFoundError("Organization not found.")
    subject, body = trial_follow_up(
        student_name=lead.student_name,
        institute_name=org.name,
        follow_up_date=trial.follow_up_date or date.today(),
    )
    return contact.email, subject, body, "trial_follow_up", f"/trials/{trial.id}"


def _process_reminder(reminder_id: str, expected_kind: str, task) -> str:
    now = datetime.now(timezone.utc)
    reminder = store.get_reminder(reminder_id)
    if reminder is None or reminder.kind != expected_kind:
        return "missing"
    if reminder.scheduled_at > now:
        return "not_due"
    reminder = store.claim_reminder(reminder_id=reminder_id, now=now)
    if reminder is None:
        return "already_claimed"

    try:
        recipient, subject, body, notification_type, link = _email_context(reminder)
    except NotFoundError as exc:
        reason = "not_eligible"
        if str(exc) == "Lead has enrolled.":
            _update_reminder(reminder, status="cancelled", error_code="lead_enrolled")
            return "cancelled"
        _skip_reminder(reminder, reason)
        return "skipped"

    key = reminder.idempotency_key
    delivery = store.get_email_delivery(
        org_id=reminder.organization_id, idempotency_key=key
    )
    if delivery and delivery.status == "sent":
        _update_reminder(
            reminder, status="sent", provider_message_id=delivery.provider_message_id
        )
        return "already_sent"
    if delivery and delivery.status == "sending":
        _update_reminder(
            reminder, status="failed", error_code="delivery_outcome_unknown"
        )
        create_user_notification(
            org_id=reminder.organization_id,
            user_id=reminder.user_id,
            notification_type="system",
            title="Email delivery needs review",
            message=(
                "SMTP did not confirm the prior attempt. The reminder was not "
                "resent to avoid a possible duplicate."
            ),
            link="/notifications",
            dedupe_key=f"delivery-unknown:{reminder.id}",
        )
        return "delivery_outcome_unknown"

    now = datetime.now(timezone.utc)
    delivery = store.save_email_delivery(
        EmailDeliveryRecord(
            id=str(uuid.uuid4()),
            organization_id=reminder.organization_id,
            user_id=reminder.user_id,
            recipient=recipient,
            template=notification_type,
            idempotency_key=key,
            provider="smtp",
            status="pending",
            created_at=now,
            updated_at=now,
        )
    )
    delivery = delivery.model_copy(
        update={"status": "sending", "updated_at": datetime.now(timezone.utc)}
    )
    store.update_email_delivery(delivery)
    try:
        result = EmailService().send(
            recipient=recipient,
            subject=subject,
            body=body,
            idempotency_key=key,
        )
    except EmailDeliveryError as exc:
        failed_delivery = delivery.model_copy(
            update={
                "status": "failed",
                "error_code": exc.code,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        store.update_email_delivery(failed_delivery)
        pending = _update_reminder(reminder, status="pending", error_code=exc.code)
        logger.warning(
            "Reminder email failed",
            extra={"organization_id": reminder.organization_id, "reminder_id": reminder.id},
        )
        if task.request.retries >= task.max_retries:
            _update_reminder(pending, status="failed", error_code=exc.code)
            raise exc
        raise task.retry(
            exc=exc,
            countdown=min(60 * (2 ** task.request.retries), 3600),
        )

    sent_delivery = delivery.model_copy(
        update={
            "provider": result.provider,
            "provider_message_id": result.message_id,
            "status": "sent",
            "error_code": None,
            "updated_at": datetime.now(timezone.utc),
        }
    )
    store.update_email_delivery(sent_delivery)
    sent = _update_reminder(
        reminder, status="sent", provider_message_id=result.message_id
    )
    if sent.status == "sent":
        create_user_notification(
            org_id=reminder.organization_id,
            user_id=reminder.user_id,
            notification_type=notification_type,
            title="Reminder email sent",
            message=f"An email was sent to {recipient}.",
            link=link,
            dedupe_key=f"reminder:{reminder.id}:sent",
        )
    logger.info(
        "Reminder email sent",
        extra={"organization_id": reminder.organization_id, "reminder_id": reminder.id},
    )
    return "sent"


@celery_app.task(
    bind=True,
    name="app.services.job_tasks.send_fee_reminder",
    max_retries=5,
)
def send_fee_reminder(self, reminder_id: str) -> str:
    return _process_reminder(reminder_id, "fee", self)


@celery_app.task(
    bind=True,
    name="app.services.job_tasks.send_trial_follow_up",
    max_retries=5,
)
def send_trial_follow_up(self, reminder_id: str) -> str:
    return _process_reminder(reminder_id, "trial", self)


@celery_app.task(name="app.services.job_tasks.recover_pending_reminders")
def recover_pending_reminders() -> int:
    now = datetime.now(timezone.utc)
    reminders = store.list_pending_reminders(now=now)
    for reminder in reminders:
        task = send_fee_reminder if reminder.kind == "fee" else send_trial_follow_up
        task.apply_async(args=[reminder.id])
    logger.info("Queued reminder recovery batch", extra={"recovered_count": len(reminders)})
    return len(reminders)


@celery_app.task(name="app.services.job_tasks.low_attendance_checks")
def low_attendance_checks() -> int:
    from app.repositories.store import store

    today = date.today()
    start = today - timedelta(days=30)
    created = 0
    day_key = today.isoformat()
    for org in store._orgs_by_id.values():
        users = [
            user for user in store._users_by_id.values()
            if user.organization_id == org.id and user.is_active
        ]
        for student in store.list_students(org_id=org.id):
            summary = store.attendance_summary(
                org_id=org.id,
                student_id=student.id,
                from_date=start,
                to_date=today,
            )
            if summary.marked_entries < 3 or summary.attendance_percentage >= 75:
                continue
            for user in users:
                create_user_notification(
                    org_id=org.id,
                    user_id=user.id,
                    notification_type="low_attendance",
                    title="Low attendance alert",
                    message=(
                        f"{student.student_name} attended "
                        f"{summary.attendance_percentage:.0f}% of marked classes "
                        "in the last 30 days."
                    ),
                    link="/attendance",
                    dedupe_key=f"low-attendance:{student.id}:{day_key}",
                )
                created += 1
    logger.info("Low attendance check completed", extra={"notifications_created": created})
    return created


@celery_app.task(name="app.services.job_tasks.weekly_institute_summaries")
def weekly_institute_summaries() -> int:
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    key = f"{iso_year}-W{iso_week:02d}"
    created = 0
    for org in store._orgs_by_id.values():
        users = [
            user for user in store._users_by_id.values()
            if user.organization_id == org.id and user.is_active
        ]
        students = store.list_students(org_id=org.id)
        fees = store.get_fee_summary(org_id=org.id)
        body = (
            f"Weekly institute summary: {len(students)} enrolled students and "
            f"{org.settings.currency} {fees.outstanding_fees:.2f} in outstanding fees."
        )
        for user in users:
            create_user_notification(
                org_id=org.id,
                user_id=user.id,
                notification_type="weekly_summary",
                title="Your weekly institute summary",
                message=body,
                link="/reports",
                dedupe_key=f"weekly-summary:{key}",
            )
            created += 1
    logger.info("Weekly institute summary completed", extra={"notifications_created": created})
    return created
