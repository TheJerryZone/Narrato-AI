import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy.engine import make_url

from app.auth.rate_limit import MemoryRateLimiter
from app.email.sender import MemoryEmailSender

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://narrato:narrato@localhost:5433/narrato_test",
)
TEST_DATABASE_CONNECTION = make_url(TEST_DATABASE_URL)
TEST_DATABASE_NAME = TEST_DATABASE_CONNECTION.database
if TEST_DATABASE_NAME is None:
    raise ValueError("TEST_DATABASE_URL must include a database name")
DATABASE_SYNC_URL = TEST_DATABASE_CONNECTION.set(
    drivername="postgresql"
).render_as_string(hide_password=False)
ADMIN_DATABASE_URL = TEST_DATABASE_CONNECTION.set(
    drivername="postgresql", database="postgres"
).render_as_string(hide_password=False)
API_ROOT = Path(__file__).parents[1]

os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("MOTION_WORKERS", "false")
os.environ.setdefault("AUTH_MODE", "development")
os.environ.setdefault("DEV_USER_EMAIL", "dev@narrato.local")

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


@dataclass(frozen=True)
class Tenant:
    user_id: str
    email: str
    organization_id: str
    workspace_id: str


@pytest.fixture(scope="session", autouse=True)
def database_setup() -> Iterator[None]:
    with psycopg.connect(ADMIN_DATABASE_URL, autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DATABASE_NAME,)
        ).fetchone()
        if exists is None:
            connection.execute(
                sql.SQL("CREATE DATABASE {}").format(sql.Identifier(TEST_DATABASE_NAME))
            )
    environment = os.environ.copy()
    environment["DATABASE_URL"] = TEST_DATABASE_URL
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=API_ROOT,
        env=environment,
        check=True,
    )
    yield


@pytest.fixture(autouse=True)
def clear_database(database_setup: None) -> Iterator[None]:
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            TRUNCATE TABLE audit_events, universe_memberships, universes,
                workspace_memberships, invitations, user_sessions,
                email_verification_tokens, password_reset_tokens,
                organization_memberships, workspaces, organizations, users
            CASCADE
            """
        )
    yield


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = Settings(
        database_url=TEST_DATABASE_URL,
        app_env="test",
        auth_mode="development",
        dev_user_email="dev@narrato.local",
    )
    with TestClient(create_app(settings)) as test_client:
        test_client.app.state.email_sender = MemoryEmailSender()
        test_client.app.state.rate_limiter = MemoryRateLimiter()
        yield test_client


@pytest.fixture
def session_client() -> Iterator[TestClient]:
    settings = Settings(
        database_url=TEST_DATABASE_URL,
        app_env="test",
        auth_mode="session",
        dev_user_email="dev@narrato.local",
    )
    with TestClient(create_app(settings)) as test_client:
        test_client.app.state.email_sender = MemoryEmailSender()
        test_client.app.state.rate_limiter = MemoryRateLimiter()
        yield test_client


@pytest.fixture
def tenant_factory() -> Callable[..., Tenant]:
    def create_tenant(
        email: str = "dev@narrato.local",
        slug: str = "example-org",
        role: str = "owner",
    ) -> Tenant:
        with psycopg.connect(DATABASE_SYNC_URL) as connection:
            role_key = {"admin": "administrator", "member": "editor"}.get(role, role)
            user = connection.execute(
                """
                INSERT INTO users (email, display_name, is_active)
                VALUES (%s, %s, true)
                RETURNING id
                """,
                (email.lower(), email.split("@")[0].title()),
            ).fetchone()
            organization = connection.execute(
                """
                INSERT INTO organizations (name, slug)
                VALUES (%s, %s)
                RETURNING id
                """,
                (f"{slug.title()} Studio", slug),
            ).fetchone()
            connection.execute(
                """
                INSERT INTO organization_memberships (organization_id, user_id, role)
                VALUES (%s, %s, %s)
                """,
                (organization[0], user[0], role_key),
            )
            workspace = connection.execute(
                """
                INSERT INTO workspaces (organization_id, name, slug, is_default)
                VALUES (%s, 'Main Workspace', 'main', true)
                RETURNING id
                """,
                (organization[0],),
            ).fetchone()
            connection.execute(
                """
                INSERT INTO workspace_memberships
                    (workspace_id, organization_id, user_id)
                VALUES (%s, %s, %s)
                """,
                (workspace[0], organization[0], user[0]),
            )
        return Tenant(
            user_id=str(user[0]),
            email=email.lower(),
            organization_id=str(organization[0]),
            workspace_id=str(workspace[0]),
        )

    return create_tenant
