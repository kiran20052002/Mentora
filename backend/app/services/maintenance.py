from datetime import date, datetime, timedelta, timezone
import uuid

from app.core.exceptions import NotFoundError
from app.repositories.store import store
from app.schemas.notifications import EmailDeliveryRecord, ReminderRecord
from app.services.email_service import EmailDeliveryError, EmailService
from app.services.email_templates import fee_reminder, trial_follow_up
from app.services.notifications import create_user_notification

def _update_reminder(
    reminder: ReminderRecord,
    *,
    status: str,
    error_code: str | None = None,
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


def _email_context(reminder: ReminderRecord) -> tuple[str, str, str, str, str]:
    if reminder.kind == "fee":
        if not reminder.fee_id:
            raise NotFoundError("Reminder fee not found.")
        fee = store.get_fee_public_for_org(
            fee_id=reminder.fee_id,
            org_id=reminder.organization_id,
        )
        if fee.status == "paid" or fee.outstanding_amount <= 0:
            raise NotFoundError("Fee is settled.")
        student = store.get_student_public_for_org(
            student_id=fee.student_id,
            org_id=reminder.organization_id,
        )
        if student.lifecycle_status != "Active":
            raise NotFoundError("Student is not eligible for reminders.")
        contact = store.get_contact_for_org(
            contact_id=student.contact_id,
            org_id=reminder.organization_id,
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
        return contact.email, subject, body, "fee_reminder", "/fees"

    if not reminder.trial_id:
        raise NotFoundError("Reminder trial not found.")
    trial = store.get_trial_for_org(
        trial_id=reminder.trial_id,
        org_id=reminder.organization_id,
    )
    if trial.status != "Completed" or trial.outcome == "enrolled":
        raise NotFoundError("Trial is no longer eligible for follow-up.")
    if any(
        student.lead_id == trial.lead_id
        for student in store.list_students(org_id=reminder.organization_id)
    ):
        raise NotFoundError("Lead has enrolled.")
    lead = store.get_lead_for_org(
        lead_id=trial.lead_id,
        org_id=reminder.organization_id,
    )
    contact = store.get_contact_for_org(
        contact_id=lead.contact_id,
        org_id=reminder.organization_id,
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


def process_due_reminders(
    limit: int = 500,
    org_id: str | None = None,
) -> dict[str, int]:
    now = datetime.now(timezone.utc)
    counts = {"sent": 0, "failed": 0, "skipped": 0, "already_sent": 0}

    for reminder in store.list_pending_reminders(
        now=now,
        limit=limit,
        org_id=org_id,
    ):
        claimed = store.claim_reminder(reminder_id=reminder.id, now=now)
        if claimed is None:
            continue
        try:
            recipient, subject, body, notification_type, link = _email_context(claimed)
        except NotFoundError as exc:
            if str(exc) == "Lead has enrolled.":
                _update_reminder(claimed, status="cancelled", error_code="lead_enrolled")
            else:
                _update_reminder(claimed, status="skipped", error_code="not_eligible")
            counts["skipped"] += 1
            continue

        delivery = store.get_email_delivery(
            org_id=claimed.organization_id,
            idempotency_key=claimed.idempotency_key,
        )
        if delivery and delivery.status == "sent":
            _update_reminder(
                claimed,
                status="sent",
                provider_message_id=delivery.provider_message_id,
            )
            counts["already_sent"] += 1
            continue
        if delivery and delivery.status == "sending":
            _update_reminder(
                claimed,
                status="failed",
                error_code="delivery_outcome_unknown",
            )
            create_user_notification(
                org_id=claimed.organization_id,
                user_id=claimed.user_id,
                notification_type="system",
                title="Email delivery needs review",
                message=(
                    "SMTP did not confirm the prior attempt. The reminder was not "
                    "resent to avoid a possible duplicate."
                ),
                link="/notifications",
                dedupe_key=f"delivery-unknown:{claimed.id}",
            )
            counts["failed"] += 1
            continue

        delivery = store.save_email_delivery(
            EmailDeliveryRecord(
                id=str(uuid.uuid4()),
                organization_id=claimed.organization_id,
                user_id=claimed.user_id,
                recipient=recipient,
                template=notification_type,
                idempotency_key=claimed.idempotency_key,
                provider="smtp",
                status="sending",
                created_at=now,
                updated_at=now,
            )
        )
        try:
            result = EmailService().send(
                recipient=recipient,
                subject=subject,
                body=body,
                idempotency_key=claimed.idempotency_key,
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
            pending = _update_reminder(
                claimed,
                status="pending",
                error_code=exc.code,
            )
            if pending.attempt_count >= 5:
                _update_reminder(pending, status="failed", error_code=exc.code)
            counts["failed"] += 1
            continue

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
            claimed,
            status="sent",
            provider_message_id=result.message_id,
        )
        if sent.status == "sent":
            create_user_notification(
                org_id=sent.organization_id,
                user_id=sent.user_id,
                notification_type=notification_type,
                title="Reminder email sent",
                message=f"An email was sent to {recipient}.",
                link=link,
                dedupe_key=f"reminder:{sent.id}:sent",
            )
        counts["sent"] += 1

    return counts


def run_low_attendance_checks(org_id: str | None = None) -> int:
    today = date.today()
    start = today - timedelta(days=30)
    created = 0
    day_key = today.isoformat()
    for org in store._orgs_by_id.values():
        if org_id is not None and org.id != org_id:
            continue
        users = [
            user
            for user in store._users_by_id.values()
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
    return created


def run_weekly_summaries(org_id: str | None = None) -> int:
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    key = f"{iso_year}-W{iso_week:02d}"
    created = 0
    for org in store._orgs_by_id.values():
        if org_id is not None and org.id != org_id:
            continue
        users = [
            user
            for user in store._users_by_id.values()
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
    return created


