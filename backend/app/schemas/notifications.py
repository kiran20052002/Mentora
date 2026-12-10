from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr


NotificationType = Literal[
    "fee_reminder",
    "trial_follow_up",
    "low_attendance",
    "weekly_summary",
    "payment_receipt",
    "system",
]


class NotificationRecord(BaseModel):
    id: str
    organization_id: str
    user_id: str
    type: NotificationType
    title: str
    message: str
    link: str | None = None
    dedupe_key: str | None = None
    is_read: bool = False
    created_at: datetime
    read_at: datetime | None = None


class NotificationPublic(NotificationRecord):
    model_config = ConfigDict(from_attributes=True)


class EmailDeliveryRecord(BaseModel):
    id: str
    organization_id: str
    user_id: str | None = None
    recipient: EmailStr
    template: str
    idempotency_key: str
    provider: str
    provider_message_id: str | None = None
    status: Literal["pending", "sending", "sent", "failed", "skipped"]
    error_code: str | None = None
    created_at: datetime
    updated_at: datetime


class ReminderRecord(BaseModel):
    id: str
    organization_id: str
    user_id: str
    kind: Literal["fee", "trial"]
    fee_id: str | None = None
    trial_id: str | None = None
    scheduled_at: datetime
    status: Literal[
        "pending", "sending", "sent", "failed", "skipped", "cancelled"
    ] = "pending"
    idempotency_key: str
    attempt_count: int = 0
    locked_until: datetime | None = None
    provider_message_id: str | None = None
    error_code: str | None = None
    created_at: datetime
    updated_at: datetime


class FeeReminderCreateRequest(BaseModel):
    fee_id: str
    scheduled_at: datetime
