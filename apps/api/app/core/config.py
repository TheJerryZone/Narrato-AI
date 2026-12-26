from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    database_url: str
    redis_url: str | None = None
    cors_allowed_origins: str = "http://localhost:3000"
    auth_mode: Literal["session", "development"] = "session"
    dev_user_email: str = "dev@narrato.local"
    web_app_url: str = "http://localhost:3000"
    email_backend: Literal["smtp", "disabled"] = "disabled"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = True
    email_from: str = "Narrato <no-reply@narrato.local>"
    session_idle_hours: int = Field(default=12, gt=0)
    session_absolute_hours: int = Field(default=24, gt=0)
    session_remember_days: int = Field(default=30, gt=0)
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_root: str = "./var/assets"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str | None = None
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    ai_default_provider: Literal["gemini"] | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_image_model: str = "gemini-3.1-flash-image"
    gemini_speech_model: str = "gemini-3.8-flash-tts"
    motion_workers: bool = True
    gemini_video_model: str = "gemini-omni-1.2-flash"
    ai_request_timeout_s: float = Field(default=60.0, gt=0, le=300)

    @model_validator(mode="after")
    def validate_configuration(self) -> "Settings":
        if self.smtp_host is not None:
            self.smtp_host = self.smtp_host.strip() or None
        if self.app_env == "production" and self.auth_mode == "development":
            raise ValueError("development authentication is not allowed in production")
        if self.email_backend == "smtp" and not (
            self.smtp_host and self.smtp_host.strip()
        ):
            raise ValueError("SMTP_HOST is required when EMAIL_BACKEND=smtp")
        if self.storage_backend == "s3" and not self.s3_bucket:
            raise ValueError("S3_BUCKET is required when STORAGE_BACKEND=s3")
        if self.ai_default_provider == "gemini" and not (
            self.gemini_api_key and self.gemini_api_key.get_secret_value().strip()
        ):
            raise ValueError(
                "GEMINI_API_KEY is required when AI_DEFAULT_PROVIDER=gemini"
            )
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
