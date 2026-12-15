from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.conftest import Tenant
from tests.test_universes import universe_payload


def test_tenant_isolation_for_list_get_and_create(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant_a = tenant_factory("a@example.test", "studio-a")
    tenant_b = tenant_factory("b@example.test", "studio-b")
    created = client.post(
        f"/api/v1/workspaces/{tenant_a.workspace_id}/universes",
        json=universe_payload(),
        headers={"X-Narrato-Dev-User": tenant_a.email},
    )
    assert created.status_code == 201
    headers = {"X-Narrato-Dev-User": tenant_b.email}

    list_response = client.get(
        f"/api/v1/workspaces/{tenant_a.workspace_id}/universes", headers=headers
    )
    get_response = client.get(
        f"/api/v1/workspaces/{tenant_a.workspace_id}/universes/{created.json()['id']}",
        headers=headers,
    )
    create_response = client.post(
        f"/api/v1/workspaces/{tenant_a.workspace_id}/universes",
        json=universe_payload(name="Unauthorized"),
        headers=headers,
    )

    assert list_response.status_code == 404
    assert get_response.status_code == 404
    assert create_response.status_code == 404
    assert list_response.json()["error"]["code"] == "workspace_not_found"


def test_universe_cannot_be_read_through_another_workspace(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant_a = tenant_factory("a@example.test", "studio-a")
    tenant_b = tenant_factory("b@example.test", "studio-b")
    universe = client.post(
        f"/api/v1/workspaces/{tenant_a.workspace_id}/universes",
        json=universe_payload(),
        headers={"X-Narrato-Dev-User": tenant_a.email},
    ).json()
    response = client.get(
        f"/api/v1/workspaces/{tenant_b.workspace_id}/universes/{universe['id']}",
        headers={"X-Narrato-Dev-User": tenant_b.email},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "universe_not_found"


def test_viewer_can_list_but_cannot_create(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    viewer = tenant_factory("viewer@example.test", "viewer-studio", "viewer")
    path = f"/api/v1/workspaces/{viewer.workspace_id}/universes"

    headers = {"X-Narrato-Dev-User": viewer.email}
    listing = client.get(path, headers=headers)
    created = client.post(path, json=universe_payload(name="Denied"), headers=headers)

    assert listing.status_code == 200
    assert listing.json()["items"] == []
    assert created.status_code == 403
    assert created.json()["error"]["code"] == "permission_denied"
