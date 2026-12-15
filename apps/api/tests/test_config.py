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


def test_settings_repr_masks_secrets() -> None:
    settings = Settings(
        database_url="postgresql+psycopg://localhost/narrato",
        s3_secret_access_key="test-secret",
    )

    assert "test-secret" not in repr(settings)
