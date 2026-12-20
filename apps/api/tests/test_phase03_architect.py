"""Phase 03 Universe Architect tests: identity/settings, entities, relationships, versions, timeline, graph, insights."""

from collections.abc import Callable
from uuid import uuid4

from fastapi.testclient import TestClient

from tests.conftest import Tenant


def _create_universe(
    client: TestClient, workspace_id: str, name: str = "Aethelgard"
) -> dict:
    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/universes",
        json={
            "name": name,
            "tagline": "Where tides remember the dead",
            "description": "An oceanic dark-fantasy archipelago.",
            "genre": "dark_fantasy",
            "custom_genre": "Pelagic Mythpunk",
            "universe_type": "original",
            "primary_language": "en",
            "settings": {
                "core_concept": "Living coral continents drift across an abyssal sea.",
                "subgenres": ["Political Intrigue", "Mythic", "mythic"],
                "world_configuration": "single_planet",
                "central_conflict": "The Tide-Lords hoard the salt memories.",
                "calendar_name": "Tidal Reckoning",
                "time_unit_label": "tide",
                "epoch_label": "After the First Ebb",
            },
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_birth_of_universe_and_settings_version_conflict(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    u = _create_universe(client, tenant.workspace_id)
    assert u["tagline"] == "Where tides remember the dead"
    assert u["custom_genre"] == "Pelagic Mythpunk"
    assert u["genre"] == "dark_fantasy"

    detail = client.get(f"/api/v1/universes/{u['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["settings"]["calendar_name"] == "Tidal Reckoning"
    assert body["settings"]["subgenres"] == ["Political Intrigue", "Mythic"]
    assert body["settings"]["version"] == 1

    ok = client.put(
        f"/api/v1/universes/{u['id']}/settings",
        json={"expected_version": 1, "narrative_tone": "Elegiac and tense"},
    )
    assert ok.status_code == 200
    assert ok.json()["version"] == 2
    assert ok.json()["narrative_tone"] == "Elegiac and tense"

    conflict = client.put(
        f"/api/v1/universes/{u['id']}/settings",
        json={"expected_version": 1, "narrative_tone": "Stale"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "version_conflict"


def test_entities_hierarchy_validation_delete_restore_and_versions(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    u = _create_universe(client, tenant.workspace_id)
    uid = u["id"]

    # Continent without parent rejected
    bad_parent = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "continent", "name": "Orphan"},
    )
    assert bad_parent.status_code == 422

    # Unknown attribute key rejected
    bad_attr = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={
            "entity_type": "world",
            "name": "Pelagos",
            "attributes": {"unknown_key": "nope"},
        },
    )
    assert bad_attr.status_code == 422

    # Create world -> continent -> location
    world = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={
            "entity_type": "world",
            "name": "Pelagos",
            "summary": "An endless ocean world",
            "attributes": {"world_kind": "planet", "climate": "Monsoon"},
            "canon_status": "canon",
        },
    )
    assert world.status_code == 201, world.text
    world_id = world.json()["id"]

    # Duplicate name under same parent -> 409
    dup = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "world", "name": "pelagos"},
    )
    assert dup.status_code == 409

    continent = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={
            "entity_type": "continent",
            "name": "Sunken Reach",
            "parent_id": world_id,
        },
    )
    assert continent.status_code == 201
    continent_id = continent.json()["id"]

    city = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={
            "entity_type": "location",
            "name": "Saltspire",
            "parent_id": continent_id,
            "attributes": {"location_kind": "city"},
        },
    )
    assert city.status_code == 201
    city_id = city.json()["id"]

    # Update + version history + revert
    upd = client.patch(
        f"/api/v1/universes/{uid}/entities/{city_id}",
        json={"expected_version": 1, "summary": "Capital of glass docks"},
    )
    assert upd.status_code == 200
    assert upd.json()["version"] == 2

    stale = client.patch(
        f"/api/v1/universes/{uid}/entities/{city_id}",
        json={"expected_version": 1, "summary": "Stale"},
    )
    assert stale.status_code == 409

    versions = client.get(f"/api/v1/universes/{uid}/entities/{city_id}/versions")
    assert versions.status_code == 200
    assert len(versions.json()) == 2

    reverted = client.post(
        f"/api/v1/universes/{uid}/entities/{city_id}/versions/1/revert"
    )
    assert reverted.status_code == 200
    assert reverted.json()["summary"] is None
    assert reverted.json()["version"] == 3

    # Delete world without cascade -> 409; with cascade -> 204; restore brings back
    blocked = client.delete(f"/api/v1/universes/{uid}/entities/{world_id}")
    assert blocked.status_code == 409
    cascaded = client.delete(
        f"/api/v1/universes/{uid}/entities/{world_id}?cascade=true"
    )
    assert cascaded.status_code == 204
    assert client.get(f"/api/v1/universes/{uid}/entities/{world_id}").status_code == 404

    restored = client.post(f"/api/v1/universes/{uid}/entities/{world_id}/restore")
    assert restored.status_code == 200
    assert client.get(f"/api/v1/universes/{uid}/entities/{city_id}").status_code == 200


def test_relationships_timeline_graph_insights_and_search(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _create_universe(client, tenant.workspace_id)["id"]

    civ_a = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "civilization", "name": "Vaelor"},
    ).json()["id"]
    civ_b = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "civilization", "name": "Khoros"},
    ).json()["id"]

    # Undirected alliance normalized: duplicate in reverse order -> 409
    r1 = client.post(
        f"/api/v1/universes/{uid}/relationships",
        json={
            "source_entity_id": civ_a,
            "target_entity_id": civ_b,
            "relationship_type": "alliance",
        },
    )
    assert r1.status_code == 201
    r2 = client.post(
        f"/api/v1/universes/{uid}/relationships",
        json={
            "source_entity_id": civ_b,
            "target_entity_id": civ_a,
            "relationship_type": "alliance",
        },
    )
    assert r2.status_code == 409

    # Custom relationship requires label
    bad_custom = client.post(
        f"/api/v1/universes/{uid}/relationships",
        json={
            "source_entity_id": civ_a,
            "target_entity_id": civ_b,
            "relationship_type": "custom",
        },
    )
    assert bad_custom.status_code == 422

    # Timeline with negative and decimal sort_keys
    period = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={
            "entity_type": "historical_period",
            "name": "Age of Salt",
            "sort_key": -500,
            "end_sort_key": 100,
            "display_date": "-500 to 100 T",
        },
    ).json()["id"]
    client.post(
        f"/api/v1/universes/{uid}/entities",
        json={
            "entity_type": "historical_event",
            "name": "Treaty of Glass",
            "parent_id": period,
            "sort_key": 12.5,
            "display_date": "12.5 T",
        },
    )
    ev_res = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={
            "entity_type": "historical_event",
            "name": "The First Ebb",
            "parent_id": period,
            "sort_key": -400,
            "display_date": "-400 T",
        },
    )
    assert ev_res.status_code == 201
    ev_id = ev_res.json()["id"]
    # Editing and deleting a saved Chronicle entry with Decimal sort_key works
    ev_upd = client.patch(
        f"/api/v1/universes/{uid}/entities/{ev_id}",
        json={"expected_version": 1, "summary": "The ocean receded for a season"},
    )
    assert ev_upd.status_code == 200, ev_upd.text
    assert ev_upd.json()["version"] == 2
    assert client.delete(f"/api/v1/universes/{uid}/entities/{ev_id}").status_code == 204
    assert (
        client.post(f"/api/v1/universes/{uid}/entities/{ev_id}/restore").status_code
        == 200
    )
    # Rule without statement -> shows up in insights
    client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "rule", "name": "Unwritten Law"},
    )

    tl = client.get(f"/api/v1/universes/{uid}/timeline")
    assert tl.status_code == 200
    events = tl.json()["events"]
    assert [e["name"] for e in events] == ["The First Ebb", "Treaty of Glass"]

    graph = client.get(f"/api/v1/universes/{uid}/graph")
    assert graph.status_code == 200
    assert len(graph.json()["nodes"]) == 6
    assert any(e["relationship_type"] == "contains" for e in graph.json()["edges"])

    insights = client.get(f"/api/v1/universes/{uid}/insights")
    assert insights.status_code == 200
    assert any(
        r["name"] == "Unwritten Law" for r in insights.json()["rules_without_scope"]
    )

    search = client.get(f"/api/v1/universes/{uid}/search?q=Treaty")
    assert search.status_code == 200
    assert len(search.json()) == 1
    assert search.json()[0]["name"] == "Treaty of Glass"


def test_rbac_canon_approval_and_tenant_isolation(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    import psycopg

    from app.core.config import Settings
    from app.main import create_app
    from tests.conftest import DATABASE_SYNC_URL, TEST_DATABASE_URL

    owner = tenant_factory()
    uid = _create_universe(client, owner.workspace_id)["id"]

    other = tenant_factory(email="outsider@other.test", slug="other-org", role="owner")

    def _client_for(email: str) -> TestClient:
        return TestClient(
            create_app(
                Settings(
                    database_url=TEST_DATABASE_URL,
                    app_env="test",
                    auth_mode="development",
                    dev_user_email=email,
                )
            )
        )

    with _client_for(other.email) as other_client:
        assert other_client.get(f"/api/v1/universes/{uid}").status_code == 404

    def _add_member(email: str, role: str) -> None:
        with psycopg.connect(DATABASE_SYNC_URL) as conn:
            row = conn.execute(
                "INSERT INTO users (email, display_name, is_active) VALUES (%s, %s, true) RETURNING id",
                (email, email.split("@")[0].title()),
            ).fetchone()
            assert row is not None
            user_id = row[0]
            conn.execute(
                "INSERT INTO organization_memberships (organization_id, user_id, role) VALUES (%s, %s, %s)",
                (owner.organization_id, user_id, role),
            )
            conn.execute(
                "INSERT INTO workspace_memberships (workspace_id, organization_id, user_id) VALUES (%s, %s, %s)",
                (owner.workspace_id, owner.organization_id, user_id),
            )

    _add_member("viewer@studio.test", "viewer")
    with _client_for("viewer@studio.test") as viewer_client:
        assert viewer_client.get(f"/api/v1/universes/{uid}").status_code == 200
        assert (
            viewer_client.post(
                f"/api/v1/universes/{uid}/entities",
                json={"entity_type": "world", "name": "Blocked"},
            ).status_code
            == 403
        )

    _add_member("writer@studio.test", "writer")
    with _client_for("writer@studio.test") as writer_client:
        draft = writer_client.post(
            f"/api/v1/universes/{uid}/entities",
            json={
                "entity_type": "world",
                "name": "Draft World",
                "canon_status": "draft",
            },
        )
        assert draft.status_code == 201
        canon = writer_client.post(
            f"/api/v1/universes/{uid}/entities",
            json={
                "entity_type": "world",
                "name": "Canon World",
                "canon_status": "canon",
            },
        )
        assert canon.status_code == 403
        assert canon.json()["error"]["code"] == "canon_requires_approval"
    assert str(uuid4()) != uid
