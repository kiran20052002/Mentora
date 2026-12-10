from email.message import EmailMessage
from dataclasses import dataclass
import hashlib
import smtplib
from email.utils import make_msgid

from app.core.config import get_settings


class EmailDeliveryError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class EmailSendResult:
    provider: str
    message_id: str | None


class EmailService:
    """SMTP adapter for CRM email delivery."""

    def send(
        self,
        *,
        recipient: str,
        subject: str,
        body: str,
        idempotency_key: str | None = None,
    ) -> EmailSendResult:
        return self._send_smtp(
            recipient=recipient,
            subject=subject,
            body=body,
            idempotency_key=idempotency_key,
        )

    def _send_smtp(
        self,
        *,
        recipient: str,
        subject: str,
        body: str,
        idempotency_key: str | None,
    ) -> EmailSendResult:
        settings = get_settings()
        sender = settings.smtp_sender_email
        if not settings.smtp_host or not sender:
            raise EmailDeliveryError("email_not_configured")

        message = EmailMessage()
        message["From"] = sender
        message["To"] = recipient
        message["Subject"] = subject
        digest = hashlib.sha256(
            (idempotency_key or make_msgid()).encode()
        ).hexdigest()[:32]
        message["Message-ID"] = f"<{digest}@mentora.local>"
        message.set_content(body)

        try:
            username = settings.smtp_username
            password = (
                settings.smtp_password.get_secret_value()
                if settings.smtp_password is not None
                else ""
            )
            if bool(username) != bool(password):
                raise EmailDeliveryError("email_auth_not_configured")
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
            ) as client:
                if settings.smtp_use_tls:
                    client.starttls()
                if username and password:
                    client.login(username, password)
                refused = client.send_message(message)
                if refused:
                    raise EmailDeliveryError("email_recipient_rejected")
                return EmailSendResult(
                    provider="smtp",
                    message_id=message.get("Message-ID"),
                )
        except EmailDeliveryError:
            raise
        except (OSError, smtplib.SMTPException):
            raise EmailDeliveryError("email_delivery_failed") from None
