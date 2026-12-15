from collections.abc import Callable

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.conftest import TEST_DATABASE_URL, Tenant


def test_session_auth_without_token_returns_401() -> None:
    settings = Settings(
        database_url=TEST_DATABASE_URL,
        app_env="test",
        auth_mode="session",
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"


def test_unknown_development_identity_returns_401(client: TestClient) -> None:
    response = client.get(
        "/api/v1/me",
        headers={"X-Narrato-Dev-User": "unknown@example.test"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"


def test_me_returns_memberships_and_workspaces(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory("member@example.test", "member-studio", "editor")
    response = client.get(
        "/api/v1/me",
        headers={"X-Narrato-Dev-User": tenant.email},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["auth_mode"] == "development"
    assert result["user"]["email"] == tenant.email
    assert result["organizations"][0]["role"] == "editor"
    assert result["organizations"][0]["workspaces"][0]["id"] == tenant.workspace_id
