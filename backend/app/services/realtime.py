import asyncio
import logging

import socketio

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.security import decode_access_token
from app.repositories.store import store
from app.schemas.auth import UserRecord

logger = logging.getLogger("mentora.realtime")
settings = get_settings()
socket_server = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=settings.cors_origins,
    logger=False,
    engineio_logger=False,
)


def authenticated_socket_user(token: str | None) -> UserRecord | None:
    if not isinstance(token, str):
        return None
    try:
        payload = decode_access_token(token)
    except AuthenticationError:
        logger.info("Socket.IO connection rejected after authentication failure")
        return None
    if store.is_token_revoked(payload["jti"]):
        return None
    user = store.get_user_by_id(payload["sub"])
    if (
        user is None
        or not user.is_active
        or user.organization_id != payload.get("org_id")
    ):
        return None
    return user


@socket_server.event
async def connect(sid: str, environ: dict, auth: dict | None = None) -> bool:
    token = auth.get("token") if isinstance(auth, dict) else None
    user = authenticated_socket_user(token)
    if user is None:
        return False
    await socket_server.enter_room(sid, f"org:{user.organization_id}")
    await socket_server.enter_room(sid, f"user:{user.id}")
    return True


def publish_notification(*, user_id: str, org_id: str, payload: dict) -> None:
    _publish("notification.created", payload, f"user:{user_id}")
    _publish("dashboard.updated", {"organization_id": org_id}, f"org:{org_id}")


def _publish(event: str, payload: dict, room: str) -> None:
    async def emit() -> None:
        await socket_server.emit(event, payload, room=room)

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        try:
            asyncio.run(emit())
        except Exception:
            logger.exception("Could not publish real-time event %s", event)
    else:
        task = loop.create_task(emit())
        def log_failure(completed: asyncio.Task) -> None:
            error = completed.exception()
            if error is not None:
                logger.error(
                    "Could not publish real-time event %s: %s", event, error
                )

        task.add_done_callback(log_failure)
