from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.conftest import Tenant
from tests.test_universes import universe_payload


def test_invalid_universe_requests_use_validation_envelope(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    path = f"/api/v1/workspaces/{tenant.workspace_id}/universes"
    invalid_payloads = [
        {key: value for key, value in universe_payload().items() if key != "name"},
        universe_payload(genre="myth"),
        universe_payload(primary_language="en_US"),
        universe_payload(extra_field=True),
        universe_payload(description="x" * 5001),
    ]

    for payload in invalid_payloads:
        response = client.post(path, json=payload)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"
        assert response.json()["error"]["details"]
        assert (
            response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
        )

    response = client.get(path, params={"limit": 0})
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "query.limit"


def test_workspace_not_found(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant_factory()
    response = client.get(
        "/api/v1/workspaces/00000000-0000-0000-0000-000000000001/universes"
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "workspace_not_found"
