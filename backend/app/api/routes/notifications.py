from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.repositories.store import store
from app.schemas.auth import UserRecord
from app.schemas.notifications import NotificationPublic

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationPublic])
def list_notifications(
    unread_only: bool = False,
    current_user: UserRecord = Depends(get_current_user),
) -> list[NotificationPublic]:
    return store.list_notifications(
        org_id=current_user.organization_id,
        user_id=current_user.id,
        unread_only=unread_only,
    )


@router.get("/unread-count")
def unread_notification_count(
    current_user: UserRecord = Depends(get_current_user),
) -> dict[str, int]:
    return {
        "unread_count": store.unread_notification_count(
            org_id=current_user.organization_id,
            user_id=current_user.id,
        )
    }


@router.patch("/{notification_id}/read", response_model=NotificationPublic)
def mark_notification_read(
    notification_id: str,
    current_user: UserRecord = Depends(get_current_user),
) -> NotificationPublic:
    return store.mark_notification_read(
        notification_id=notification_id,
        org_id=current_user.organization_id,
        user_id=current_user.id,
    )


@router.post("/read-all")
def mark_all_notifications_read(
    current_user: UserRecord = Depends(get_current_user),
) -> dict[str, int]:
    """Mark all of the current user's unread notifications as read in one call."""
    return {
        "updated": store.mark_all_notifications_read(
            org_id=current_user.organization_id,
            user_id=current_user.id,
        )
    }
