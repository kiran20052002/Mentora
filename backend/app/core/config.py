from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    app_name: str = "Mentora API"
    app_env: str = "development"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: list[str] = ["http://localhost:5173"]
    mongodb_url: str | None = None
    mongodb_database: str = "mentora"
    testing: bool = False

    jwt_secret_key: str = "dev-insecure-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    auth_rate_limit_requests: int = 10
    auth_rate_limit_window_seconds: int = 60

    groq_api_key: SecretStr | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    ai_request_timeout_seconds: float = Field(default=30, gt=0, le=120)
    ai_monthly_request_limit_per_org: int = Field(default=100, gt=0)
    ai_max_output_tokens: int = Field(default=1200, gt=0, le=8192)

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_sender_email: str | None = None
    smtp_use_tls: bool = True
    smtp_timeout_seconds: float = 15
    redis_host: str | None = None
    redis_port: int | None = Field(default=None, gt=0, le=65535)
    redis_username: str = "default"
    redis_password: SecretStr | None = None
    redis_tls: bool = True
    celery_result_backend: str | None = None
    reminder_recovery_interval_seconds: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
