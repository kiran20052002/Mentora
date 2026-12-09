import logging
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("mentora.exceptions")


class AppError(Exception):
    """Base application exception with HTTP status and machine-readable code."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class AuthenticationError(AppError):
    """Raised when credentials or authentication tokens are invalid or missing."""

    def __init__(self, message: str = "Authentication failed.") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, "authentication_error", message)


class AuthorizationError(AppError):
    """Raised when an authenticated user lacks permission for a resource."""

    def __init__(
        self, message: str = "You do not have permission to access this resource."
    ) -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, "forbidden", message)


class ConflictError(AppError):
    """Raised when a resource conflicts with existing state (e.g., duplicate email)."""

    def __init__(self, message: str = "Resource already exists.") -> None:
        super().__init__(status.HTTP_409_CONFLICT, "conflict", message)


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, "not_found", message)


class BadRequestError(AppError):
    """Raised when a request violates domain or state-transition rules."""

    def __init__(self, message: str = "Invalid request.") -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, "bad_request", message)


class RateLimitExceededError(AppError):
    """Raised when a client exceeds the allowed request rate."""

    def __init__(
        self, message: str = "Too many requests. Please try again later."
    ) -> None:
        super().__init__(
            status.HTTP_429_TOO_MANY_REQUESTS, "rate_limit_exceeded", message
        )


class ServiceUnavailableError(AppError):
    """Raised when a configured external service cannot fulfill a request."""

    def __init__(self, message: str = "The requested service is unavailable.") -> None:
        super().__init__(
            status.HTTP_503_SERVICE_UNAVAILABLE, "service_unavailable", message
        )


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: object | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload: dict[str, object] = {
        "error": {
            "code": code,
            "message": message,
        }
    }
    if details is not None:
        payload["error"]["details"] = details  # type: ignore[index]
    return JSONResponse(status_code=status_code, content=payload, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized application, HTTP, validation, and fallback error handlers."""

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status_code == status.HTTP_401_UNAUTHORIZED
            else None
        )
        return _error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            headers=headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            return _error_response(
                status_code=status.HTTP_404_NOT_FOUND,
                code="not_found",
                message=f"Route '{request.url.path}' was not found.",
            )
        return _error_response(
            status_code=exc.status_code,
            code="http_error",
            message=str(exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = [
            {
                "loc": err.get("loc"),
                "msg": err.get("msg"),
                "type": err.get("type"),
            }
            for err in exc.errors()
        ]
        return _error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="validation_error",
            message="Request validation failed.",
            details=sanitized_errors,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled error on %s %s: %s", request.method, request.url.path, exc
        )
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_server_error",
            message="An unexpected internal error occurred.",
        )
