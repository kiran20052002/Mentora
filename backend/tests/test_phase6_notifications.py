from datetime import date, datetime, timedelta, timezone

import pytest

from app.core.security import decode_access_token, create_access_token
from app.repositories.store import store
from app.schemas.notifications import (
    EmailDeliveryRecord,
    NotificationRecord,
    ReminderRecord,
)
from app.services.email_service import EmailSendResult
from app.services.job_tasks import _process_reminder
from app.services.realtime import authenticated_socket_user


def _register(client, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "name": "Phase Six Owner",
            "email": email,
            "password": "StrongPass1",
            "organization_name": "Phase Six Academy",
        },
    )
    assert response.status_code == 201
    data = response.json()
    return {
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "token": data["access_token"],
        "user": data["user"],
    }


def _lead(client, headers, email="parent@example.com"):
    contact = client.post(
        "/contacts",
        headers=headers,
        json={
            "parent_name": "Parent Name",
            "email": email,
            "phone": "+1-555-0101",
        },
    ).json()
    lead = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact["id"],
            "student_name": "Student One",
            "grade": "Grade 8",
            "subject": "Science",
            "source": "website",
        },
    ).json()
    client.patch(
        f"/leads/{lead['id']}/stage",
        headers=headers,
        json={"stage": "Qualified"},
    )
    return lead


def _student_and_fee(client, headers, email="parent@example.com"):
    lead = _lead(client, headers, email)
    student = client.post(f"/leads/{lead['id']}/convert", headers=headers).json()
    fee = client.post(
        "/fees",
        headers=headers,
        json={
            "student_id": student["id"],
            "title": "Tuition",
            "fee_type": "one_time",
            "amount": 120,
            "installments": [],
        },
    ).json()
    return lead, student, fee


def _schedule_fee_reminder(client, headers, fee_id: str):
    scheduled_at = datetime.now(timezone.utc) + timedelta(days=1)
    return client.post(
        "/reminders/fees",
        headers=headers,
        json={"fee_id": fee_id, "scheduled_at": scheduled_at.isoformat()},
    )


def test_notification_operations_are_user_and_organization_scoped(client):
    first = _register(client, "phase6-notify@example.com")
    second = _register(client, "phase6-notify-other@example.com")
    org_id = first["user"]["organization_id"]
    record = store.create_notification(
        NotificationRecord(
            id="notice-1",
            organization_id=org_id,
            user_id=first["user"]["id"],
            type="system",
            title="Welcome",
            message="A notification for this user.",
            created_at=datetime.now(timezone.utc),
        )
    )

    listed = client.get("/notifications", headers=first["headers"])
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [record.id]
    assert client.get("/notifications", headers=second["headers"]).json() == []
    assert client.get("/notifications/unread-count", headers=first["headers"]).json() == {
        "unread_count": 1
    }

    marked = client.patch(
        f"/notifications/{record.id}/read", headers=first["headers"]
    )
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True
    assert client.get("/notifications/unread-count", headers=first["headers"]).json() == {
        "unread_count": 0
    }
    assert client.patch(
        f"/notifications/{record.id}/read", headers=second["headers"]
    ).status_code == 404


def test_fee_reminder_schedule_is_idempotent_and_rejects_settled_fees(client):
    owner = _register(client, "phase6-reminder@example.com")
    _, _, fee = _student_and_fee(client, owner["headers"])
    scheduled_at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    payload = {"fee_id": fee["id"], "scheduled_at": scheduled_at}
    first = client.post("/reminders/fees", headers=owner["headers"], json=payload)
    second = client.post("/reminders/fees", headers=owner["headers"], json=payload)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    payment = client.post(
        f"/fees/{fee['id']}/payments",
        headers=owner["headers"],
        json={
            "amount": 120,
            "method": "UPI",
            "payment_date": date.today().isoformat(),
            "idempotency_key": "phase6-settle-fee",
        },
    )
    assert payment.status_code == 201
    settled_schedule = client.post(
        "/reminders/fees",
        headers=owner["headers"],
        json={
            "fee_id": fee["id"],
            "scheduled_at": (
                datetime.now(timezone.utc) + timedelta(days=2)
            ).isoformat(),
        },
    )
    assert settled_schedule.status_code == 400


def test_fee_reminder_rechecks_balance_and_prevents_duplicate_delivery(
    client, monkeypatch
):
    owner = _register(client, "phase6-send@example.com")
    _, _, fee = _student_and_fee(client, owner["headers"])
    response = _schedule_fee_reminder(client, owner["headers"], fee["id"])
    reminder = ReminderRecord.model_validate(response.json()).model_copy(
        update={"scheduled_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    store.update_reminder(reminder)
    calls = []

    class FakeEmailService:
        def send(self, **kwargs):
            calls.append(kwargs)
            return EmailSendResult(provider="smtp", message_id="<test-message>")

    monkeypatch.setattr("app.services.job_tasks.EmailService", FakeEmailService)
    assert _process_reminder(reminder.id, "fee", None) == "sent"
    assert _process_reminder(reminder.id, "fee", None) == "already_claimed"
    assert len(calls) == 1
    delivery = store.get_email_delivery(
        org_id=reminder.organization_id,
        idempotency_key=reminder.idempotency_key,
    )
    assert delivery.status == "sent"
    assert delivery.provider_message_id == "<test-message>"


def test_fee_reminder_skips_if_settled_after_scheduling(client, monkeypatch):
    owner = _register(client, "phase6-settled-before-send@example.com")
    _, _, fee = _student_and_fee(client, owner["headers"])
    response = _schedule_fee_reminder(client, owner["headers"], fee["id"])
    reminder = ReminderRecord.model_validate(response.json()).model_copy(
        update={"scheduled_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    store.update_reminder(reminder)
    paid = client.post(
        f"/fees/{fee['id']}/payments",
        headers=owner["headers"],
        json={
            "amount": 120,
            "method": "UPI",
            "payment_date": date.today().isoformat(),
            "idempotency_key": "phase6-settle-before-job",
        },
    )
    assert paid.status_code == 201

    class UnexpectedEmailService:
        def send(self, **kwargs):
            pytest.fail("A settled fee must not trigger an email.")

    monkeypatch.setattr(
        "app.services.job_tasks.EmailService", UnexpectedEmailService
    )
    assert _process_reminder(reminder.id, "fee", None) == "skipped"
    assert store.get_reminder(reminder.id).status == "skipped"


def test_ambiguous_smtp_attempt_is_not_resent(client, monkeypatch):
    owner = _register(client, "phase6-ambiguous@example.com")
    _, _, fee = _student_and_fee(client, owner["headers"])
    response = _schedule_fee_reminder(client, owner["headers"], fee["id"])
    reminder = ReminderRecord.model_validate(response.json()).model_copy(
        update={"scheduled_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    store.update_reminder(reminder)
    now = datetime.now(timezone.utc)
    store.save_email_delivery(
        EmailDeliveryRecord(
            id="ambiguous-delivery",
            organization_id=reminder.organization_id,
            user_id=reminder.user_id,
            recipient="parent@example.com",
            template="fee_reminder",
            idempotency_key=reminder.idempotency_key,
            provider="smtp",
            status="sending",
            created_at=now,
            updated_at=now,
        )
    )

    class UnexpectedEmailService:
        def send(self, **kwargs):
            pytest.fail("An uncertain SMTP attempt must not be sent twice.")

    monkeypatch.setattr(
        "app.services.job_tasks.EmailService", UnexpectedEmailService
    )
    assert _process_reminder(reminder.id, "fee", None) == "delivery_outcome_unknown"
    assert store.get_reminder(reminder.id).status == "failed"


def test_fee_reminder_retries_delivery_error(monkeypatch, client):
    owner = _register(client, "phase6-retry@example.com")
    _, _, fee = _student_and_fee(client, owner["headers"])
    response = _schedule_fee_reminder(client, owner["headers"], fee["id"])
    reminder = ReminderRecord.model_validate(response.json()).model_copy(
        update={"scheduled_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    store.update_reminder(reminder)

    class RetryRequested(Exception):
        pass

    class FakeTask:
        max_retries = 5
        request = type("Request", (), {"retries": 0})()

        def retry(self, **kwargs):
            assert kwargs["countdown"] == 60
            raise RetryRequested()

    class FailingEmailService:
        def send(self, **kwargs):
            from app.services.email_service import EmailDeliveryError

            raise EmailDeliveryError("email_delivery_failed")

    monkeypatch.setattr(
        "app.services.job_tasks.EmailService", FailingEmailService
    )
    with pytest.raises(RetryRequested):
        _process_reminder(reminder.id, "fee", FakeTask())
    assert store.get_reminder(reminder.id).status == "pending"
    assert store.get_email_delivery(
        org_id=reminder.organization_id,
        idempotency_key=reminder.idempotency_key,
    ).status == "failed"


def test_payment_receipt_email_is_persisted_and_idempotent(client, monkeypatch):
    owner = _register(client, "phase6-receipt@example.com")
    _, _, fee = _student_and_fee(client, owner["headers"])
    payment = client.post(
        f"/fees/{fee['id']}/payments",
        headers=owner["headers"],
        json={
            "amount": 20,
            "method": "UPI",
            "payment_date": date.today().isoformat(),
            "idempotency_key": "phase6-receipt-payment",
        },
    ).json()
    sent = []

    class FakeEmailService:
        def send(self, **kwargs):
            sent.append(kwargs)
            return EmailSendResult(provider="smtp", message_id="<receipt-message>")

    monkeypatch.setattr("app.api.routes.fees.EmailService", FakeEmailService)
    first = client.post(
        f"/payments/{payment['id']}/receipt/email", headers=owner["headers"]
    )
    second = client.post(
        f"/payments/{payment['id']}/receipt/email", headers=owner["headers"]
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["status"] == "sent"
    assert first.json()["provider_message_id"] == "<receipt-message>"
    assert second.json()["id"] == first.json()["id"]
    assert len(sent) == 1


def test_trial_followup_is_cancelled_after_enrollment(client):
    owner = _register(client, "phase6-trial@example.com")
    lead = _lead(client, owner["headers"], "trial-parent@example.com")
    trial = client.post(
        "/trials",
        headers=owner["headers"],
        json={
            "lead_id": lead["id"],
            "scheduled_date": date.today().isoformat(),
            "scheduled_time": "10:00",
            "subject": "Science",
            "batch": "Morning",
            "assigned_tutor": "Tutor One",
        },
    ).json()
    future = date.today() + timedelta(days=2)
    outcome = client.post(
        f"/trials/{trial['id']}/outcome",
        headers=owner["headers"],
        json={
            "status": "Completed",
            "attendance": True,
            "outcome": "interested",
            "follow_up_date": future.isoformat(),
        },
    )
    assert outcome.status_code == 200
    reminders = store.list_reminders(
        org_id=owner["user"]["organization_id"],
        user_id=owner["user"]["id"],
    )
    assert len(reminders) == 1 and reminders[0].status == "pending"

    converted = client.post(
        f"/leads/{lead['id']}/convert", headers=owner["headers"]
    )
    assert converted.status_code == 201
    assert store.get_reminder(reminders[0].id).status == "cancelled"


def test_socket_authorization_validates_user_organization_and_revocation(client):
    owner = _register(client, "phase6-socket@example.com")
    assert authenticated_socket_user(owner["token"]).id == owner["user"]["id"]
    assert authenticated_socket_user("not-a-token") is None

    user = store.get_user_by_id(owner["user"]["id"])
    wrong_org_token = create_access_token(
        subject=user.id,
        organization_id="different-organization",
        role=user.role,
    )
    assert authenticated_socket_user(wrong_org_token) is None

    payload = decode_access_token(owner["token"])
    store._revoked_jtis.add(payload["jti"])
    assert authenticated_socket_user(owner["token"]) is None
