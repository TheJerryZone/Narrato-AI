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
    asyncio.run(_seed_dev())

    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        email = connection.execute("SELECT email FROM users").fetchone()
        membership = connection.execute(
            """
            SELECT organization_memberships.role, workspaces.is_default,
                   count(workspace_memberships.id)
            FROM organization_memberships
            JOIN workspaces
              ON workspaces.organization_id = organization_memberships.organization_id
            LEFT JOIN workspace_memberships
              ON workspace_memberships.workspace_id = workspaces.id
             AND workspace_memberships.user_id = organization_memberships.user_id
            GROUP BY organization_memberships.role, workspaces.is_default
            """
        ).fetchone()
        counts = connection.execute(
            """
            SELECT
                (SELECT count(*) FROM users),
                (SELECT count(*) FROM organizations),
                (SELECT count(*) FROM organization_memberships),
                (SELECT count(*) FROM workspaces),
                (SELECT count(*) FROM workspace_memberships)
            """
        ).fetchone()

    assert email == ("local-narrator@example.test",)
    assert membership == ("owner", True, 1)
    assert counts == (1, 1, 1, 1, 1)
