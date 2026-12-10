from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app.services.email_service import EmailDeliveryError, EmailService


def test_smtp_email_delivery_uses_stable_message_id(monkeypatch):
    sent_messages = []
    events = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            events.append(("connect", host, port, timeout))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def starttls(self):
            events.append(("tls",))

        def login(self, username, password):
            events.append(("login", username, password))

        def send_message(self, message):
            sent_messages.append(message)
            return {}

    monkeypatch.setattr("app.services.email_service.smtplib.SMTP", FakeSMTP)
    monkeypatch.setattr(
        "app.services.email_service.get_settings",
        lambda: SimpleNamespace(
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username="mailer",
            smtp_password=SecretStr("smtp-secret"),
            smtp_sender_email="no-reply@example.test",
            smtp_use_tls=True,
            smtp_timeout_seconds=8,
        ),
    )

    service = EmailService()
    first = service.send(
        recipient="parent@example.test",
        subject="Fee reminder",
        body="Outstanding balance",
        idempotency_key="reminder-123",
    )
    second = service.send(
        recipient="parent@example.test",
        subject="Fee reminder",
        body="Outstanding balance",
        idempotency_key="reminder-123",
    )

    assert first.provider == "smtp"
    assert first.message_id == second.message_id
    assert sent_messages[0]["To"] == "parent@example.test"
    assert events[0] == ("connect", "smtp.example.test", 587, 8)
    assert ("tls",) in events
    assert ("login", "mailer", "smtp-secret") in events


def test_smtp_email_delivery_rejects_partial_auth_configuration(monkeypatch):
    monkeypatch.setattr(
        "app.services.email_service.get_settings",
        lambda: SimpleNamespace(
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username="mailer",
            smtp_password=None,
            smtp_sender_email="no-reply@example.test",
            smtp_use_tls=True,
            smtp_timeout_seconds=8,
        ),
    )

    with pytest.raises(EmailDeliveryError) as error:
        EmailService().send(
            recipient="parent@example.test",
            subject="Receipt",
            body="Paid",
        )
    assert error.value.code == "email_auth_not_configured"
