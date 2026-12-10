import json
import logging
from datetime import datetime, timezone
from urllib.parse import quote

from celery import Celery
from celery.schedules import crontab
from celery.signals import setup_logging, worker_shutdown
from kombu import Queue

from app.core.config import get_settings

settings = get_settings()
if settings.testing:
    broker_url = "memory://"
elif settings.redis_host and settings.redis_port and settings.redis_password:
    if settings.redis_host.lower() in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("REDIS_HOST must point to a managed Redis Cloud database.")
    broker_user = quote(settings.redis_username, safe="")
    broker_password = quote(settings.redis_password.get_secret_value(), safe="")
    broker_scheme = "rediss" if settings.redis_tls else "redis"
    tls_query = "?ssl_cert_reqs=CERT_REQUIRED" if settings.redis_tls else ""
    broker_url = (
        f"{broker_scheme}://{broker_user}:{broker_password}@"
        f"{settings.redis_host}:{settings.redis_port}/0"
        f"{tls_query}"
    )
else:
    raise RuntimeError(
        "REDIS_HOST, REDIS_PORT, and REDIS_PASSWORD must be configured outside tests."
    )

celery_app = Celery(
    "mentora",
    broker=broker_url,
    backend=settings.celery_result_backend
    or ("cache+memory://" if settings.testing else broker_url),
    include=["app.services.job_tasks"],
)
celery_app.conf.update(
    task_default_queue="maintenance",
    task_queues=(
        Queue("fee_reminders"),
        Queue("trial_followups"),
        Queue("maintenance"),
    ),
    task_routes={
        "app.services.job_tasks.send_fee_reminder": {"queue": "fee_reminders"},
        "app.services.job_tasks.send_trial_follow_up": {"queue": "trial_followups"},
        "app.services.job_tasks.recover_pending_reminders": {"queue": "maintenance"},
        "app.services.job_tasks.low_attendance_checks": {"queue": "maintenance"},
        "app.services.job_tasks.weekly_institute_summaries": {"queue": "maintenance"},
    },
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "recover-pending-reminders": {
            "task": "app.services.job_tasks.recover_pending_reminders",
            "schedule": settings.reminder_recovery_interval_seconds,
        },
        "low-attendance-checks": {
            "task": "app.services.job_tasks.low_attendance_checks",
            "schedule": crontab(hour=9, minute=0),
        },
        "weekly-institute-summaries": {
            "task": "app.services.job_tasks.weekly_institute_summaries",
            "schedule": crontab(day_of_week="mon", hour=8, minute=0),
        },
    },
)


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in ("task_id", "organization_id", "reminder_id"):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


@setup_logging.connect
def configure_worker_logging(**kwargs: object) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)


@worker_shutdown.connect
def close_worker_store(**kwargs: object) -> None:
    from app.repositories.store import store

    client = getattr(store, "client", None)
    if client is not None:
        client.close()
