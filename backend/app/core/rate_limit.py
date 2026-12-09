from collections import defaultdict, deque
import time
from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitExceededError


class AuthRateLimiter:
    """In-memory sliding-window rate limiter for authentication endpoints."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, request: Request) -> None:
        """Enforce rate limit per client IP and endpoint path."""
        settings = get_settings()
        max_requests = settings.auth_rate_limit_requests
        window_seconds = settings.auth_rate_limit_window_seconds

        client_host = request.client.host if request.client else "unknown"
        key = f"{client_host}:{request.url.path}"
        now = time.monotonic()
        cutoff = now - window_seconds

        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= max_requests:
            raise RateLimitExceededError(
                "Too many authentication attempts. Please wait and try again."
            )

        bucket.append(now)

    def reset(self) -> None:
        """Clear all recorded rate-limit hits (used in tests)."""
        self._hits.clear()


auth_rate_limiter = AuthRateLimiter()


async def enforce_auth_rate_limit(request: Request) -> None:
    """FastAPI dependency to rate-limit authentication endpoints."""
    auth_rate_limiter.check(request)
