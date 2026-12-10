from datetime import datetime, timezone
import uuid

from app.repositories.store import InMemoryStore, store
from app.schemas.notifications import NotificationRecord, NotificationType
from app.services.realtime import publish_notification


def create_user_notification(
    *,
    org_id: str,
    user_id: str,
    notification_type: NotificationType,
    title: str,
    message: str,
    link: str | None = None,
    dedupe_key: str | None = None,
    data_store: InMemoryStore = store,
) -> NotificationRecord:
    record = NotificationRecord(
        id=str(uuid.uuid4()),
        organization_id=org_id,
        user_id=user_id,
        type=notification_type,
        title=title,
        message=message,
        link=link,
        dedupe_key=dedupe_key,
        created_at=datetime.now(timezone.utc),
    )
    saved = data_store.create_notification(record)
    publish_notification(
        user_id=user_id,
        org_id=org_id,
        payload=saved.model_dump(mode="json"),
    )
    return saved
