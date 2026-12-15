from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    database_url: str
    redis_url: str | None = None
    cors_allowed_origins: str = "http://localhost:3000"
    auth_mode: Literal["development", "disabled"] = "disabled"
    dev_user_email: str = "dev@narrato.local"
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_root: str = "./var/assets"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str | None = None
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    ai_default_provider: str | None = None

    @model_validator(mode="after")
    def validate_configuration(self) -> "Settings":
        if self.app_env == "production" and self.auth_mode == "development":
            raise ValueError("development authentication is not allowed in production")
        if self.storage_backend == "s3" and not self.s3_bucket:
            raise ValueError("S3_BUCKET is required when STORAGE_BACKEND=s3")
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
