from fastapi import APIRouter, Depends, status

from app.api.deps import get_current_user
from app.core.exceptions import NotFoundError
from app.repositories.store import store
from app.schemas.auth import UserRecord
from app.schemas.notifications import FeeReminderCreateRequest, ReminderRecord
from app.services.reminder_service import schedule_fee_reminder

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("", response_model=list[ReminderRecord])
async def list_reminders(
    current_user: UserRecord = Depends(get_current_user),
) -> list[ReminderRecord]:
    return store.list_reminders(
        org_id=current_user.organization_id,
        user_id=current_user.id,
    )


@router.post(
    "/fees",
    response_model=ReminderRecord,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_reminder(
    payload: FeeReminderCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
) -> ReminderRecord:
    return schedule_fee_reminder(
        payload=payload,
        org_id=current_user.organization_id,
        user_id=current_user.id,
    )


@router.get("/{reminder_id}", response_model=ReminderRecord)
async def get_reminder(
    reminder_id: str,
    current_user: UserRecord = Depends(get_current_user),
) -> ReminderRecord:
    reminder = store.get_reminder(reminder_id)
    if (
        reminder is None
        or reminder.organization_id != current_user.organization_id
        or reminder.user_id != current_user.id
    ):
        raise NotFoundError("Reminder not found.")
    return reminder
