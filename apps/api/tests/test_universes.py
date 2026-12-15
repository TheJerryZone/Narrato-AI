from collections.abc import Callable

import psycopg
from fastapi.testclient import TestClient

from tests.conftest import DATABASE_SYNC_URL, Tenant


def universe_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "The Starfall Archives",
        "description": "An expansive story universe.",
        "genre": "fantasy",
        "universe_type": "original",
        "primary_language": "en-US",
    }
    payload.update(overrides)
    return payload


def test_create_universe_records_membership_and_audit(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    response = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes",
        json=universe_payload(name="  The Starfall Archives  ", description="  Lore  "),
    )

    assert response.status_code == 201
    universe = response.json()
    assert universe["name"] == "The Starfall Archives"
    assert universe["slug"] == "the-starfall-archives"
    assert universe["description"] == "Lore"
    assert universe["created_by"]["id"] == tenant.user_id

    records = _load_records(universe["id"], tenant.user_id)
    assert records == {
        "membership_role": "owner",
        "audit_action": "universe.created",
        "audit_metadata": {"name": "The Starfall Archives"},
    }


def test_list_and_get_universes(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    first = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes",
        json=universe_payload(name="First Universe"),
    ).json()
    second = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes",
        json=universe_payload(name="Second Universe"),
    ).json()

    listing = client.get(f"/api/v1/workspaces/{tenant.workspace_id}/universes")
    detail = client.get(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes/{second['id']}"
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 2
    assert listing.json()["limit"] == 20
    assert {item["id"] for item in listing.json()["items"]} == {
        first["id"],
        second["id"],
    }
    assert detail.status_code == 200
    assert detail.json()["id"] == second["id"]


def test_slug_deduplication_for_distinct_names(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    first = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes",
        json=universe_payload(name="Star Wars"),
    )
    second = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes",
        json=universe_payload(name="Star-Wars"),
    )

    assert first.json()["slug"] == "star-wars"
    assert second.json()["slug"] == "star-wars-2"


def test_slug_truncates_normalized_unicode_expansion(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    response = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes",
        json=universe_payload(name="ﬃ" * 160),
    )

    assert response.status_code == 201
    assert len(response.json()["slug"]) <= 180


def test_duplicate_universe_name_conflicts(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    path = f"/api/v1/workspaces/{tenant.workspace_id}/universes"
    assert (
        client.post(path, json=universe_payload(name="The Same Name")).status_code
        == 201
    )

    response = client.post(path, json=universe_payload(name="the same name"))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "universe_name_taken"


def test_unicode_duplicate_universe_name_conflicts(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    path = f"/api/v1/workspaces/{tenant.workspace_id}/universes"
    assert client.post(path, json=universe_payload(name="İstanbul")).status_code == 201

    response = client.post(path, json=universe_payload(name="İstanbul"))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "universe_name_taken"


def _load_records(universe_id: str, user_id: str) -> dict[str, object]:
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        membership = connection.execute(
            """
            SELECT role FROM universe_memberships
            WHERE universe_id = %s AND user_id = %s
            """,
            (universe_id, user_id),
        ).fetchone()
        event = connection.execute(
            """
            SELECT action, metadata FROM audit_events
            WHERE target_id = %s
            """,
            (universe_id,),
        ).fetchone()
    return {
        "membership_role": membership[0],
        "audit_action": event[0],
        "audit_metadata": event[1],
    }
