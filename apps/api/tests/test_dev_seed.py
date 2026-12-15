import asyncio

import psycopg
import pytest

from app.cli import _seed_dev
from app.core.config import Settings
from tests.conftest import DATABASE_SYNC_URL, TEST_DATABASE_URL


def test_seed_dev_uses_configured_development_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        database_url=TEST_DATABASE_URL,
        dev_user_email="local-narrator@example.test",
    )
    monkeypatch.setattr("app.cli.get_settings", lambda: settings)

    asyncio.run(_seed_dev())

    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        email = connection.execute("SELECT email FROM users").fetchone()

    assert email == ("local-narrator@example.test",)
