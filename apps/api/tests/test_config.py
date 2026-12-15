import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_development_authentication() -> None:
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://localhost/narrato",
            app_env="production",
            auth_mode="development",
        )


def test_s3_requires_bucket() -> None:
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://localhost/narrato",
            storage_backend="s3",
        )


def test_smtp_requires_host() -> None:
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://localhost/narrato",
            email_backend="smtp",
        )
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://localhost/narrato",
            email_backend="smtp",
            smtp_host="  ",
        )


def test_smtp_host_is_trimmed() -> None:
    settings = Settings(
        database_url="postgresql+psycopg://localhost/narrato",
        email_backend="smtp",
        smtp_host=" localhost ",
    )

    assert settings.smtp_host == "localhost"


def test_session_auth_is_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AUTH_MODE", raising=False)
    settings = Settings(database_url="postgresql+psycopg://localhost/narrato")

    assert settings.auth_mode == "session"


def test_settings_repr_masks_secrets() -> None:
    settings = Settings(
        database_url="postgresql+psycopg://localhost/narrato",
        s3_secret_access_key="test-secret",
    )

    assert "test-secret" not in repr(settings)
