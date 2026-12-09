from email.message import EmailMessage
import smtplib

from app.core.config import get_settings


class EmailDeliveryError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class EmailService:
    """SMTP adapter for human-approved CRM email drafts."""

    def send(self, *, recipient: str, subject: str, body: str) -> None:
        settings = get_settings()
        if not settings.smtp_host or not settings.smtp_sender_email:
            raise EmailDeliveryError("email_not_configured")

        message = EmailMessage()
        message["From"] = settings.smtp_sender_email
        message["To"] = recipient
        message["Subject"] = subject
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
        except EmailDeliveryError:
            raise
        except (OSError, smtplib.SMTPException):
            raise EmailDeliveryError("email_delivery_failed") from None
