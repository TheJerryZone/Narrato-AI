"""Phase 03 tests for Living Atlas, Universe Assets, and Export/Import."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.conftest import Tenant

VALID_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _setup_universe(client: TestClient, workspace_id: str) -> str:
    res = client.post(
        f"/api/v1/workspaces/{workspace_id}/universes",
        json={
            "name": "Atlas World",
            "genre": "fantasy",
            "universe_type": "original",
            "primary_language": "en",
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_atlas_maps_features_validation_and_routes(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _setup_universe(client, tenant.workspace_id)

    world1 = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "world", "name": "Solis"},
    ).json()["id"]
    world2 = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "world", "name": "Umbra"},
    ).json()["id"]
    city_a = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "location", "name": "Dawnport", "parent_id": world1},
    ).json()["id"]
    city_b = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "location", "name": "Cinderfall", "parent_id": world1},
    ).json()["id"]
    other_city = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "location", "name": "Moonkeep", "parent_id": world2},
    ).json()["id"]
    rule = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "rule", "name": "Gravity"},
    ).json()["id"]

    m = client.post(
        f"/api/v1/universes/{uid}/atlas/maps",
        json={
            "world_entity_id": world1,
            "name": "Solis Chart",
            "width": 500,
            "height": 500,
        },
    )
    assert m.status_code == 201
    map_id = m.json()["id"]
    layers = m.json()["layers"]
    assert {layer["name"] for layer in layers} == {"Political", "Physical"}
    layer_id = layers[0]["id"]

    # Non-place type rejected
    assert (
        client.put(
            f"/api/v1/universes/{uid}/atlas/maps/{map_id}/features/{rule}",
            json={
                "layer_id": layer_id,
                "geometry_type": "point",
                "coordinates": [10, 10],
            },
        ).status_code
        == 422
    )
    # Wrong world rejected
    assert (
        client.put(
            f"/api/v1/universes/{uid}/atlas/maps/{map_id}/features/{other_city}",
            json={
                "layer_id": layer_id,
                "geometry_type": "point",
                "coordinates": [10, 10],
            },
        ).status_code
        == 422
    )
    # Out of bounds rejected
    assert (
        client.put(
            f"/api/v1/universes/{uid}/atlas/maps/{map_id}/features/{city_a}",
            json={
                "layer_id": layer_id,
                "geometry_type": "point",
                "coordinates": [999, 10],
            },
        ).status_code
        == 422
    )

    # Valid points + route relationship
    assert (
        client.put(
            f"/api/v1/universes/{uid}/atlas/maps/{map_id}/features/{city_a}",
            json={
                "layer_id": layer_id,
                "geometry_type": "point",
                "coordinates": [100, 120],
            },
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/v1/universes/{uid}/atlas/maps/{map_id}/features/{city_b}",
            json={
                "layer_id": layer_id,
                "geometry_type": "point",
                "coordinates": [300, 260],
            },
        ).status_code
        == 200
    )
    client.post(
        f"/api/v1/universes/{uid}/relationships",
        json={
            "source_entity_id": city_a,
            "target_entity_id": city_b,
            "relationship_type": "route",
            "label": "Salt Road",
        },
    )

    detail = client.get(f"/api/v1/universes/{uid}/atlas/maps/{map_id}")
    assert detail.status_code == 200
    assert len(detail.json()["features"]) == 2
    assert len(detail.json()["routes"]) == 1
    assert detail.json()["routes"][0]["label"] == "Salt Road"

    # Soft-delete hides mapped feature; restore recovers geometry intact
    assert (
        client.delete(f"/api/v1/universes/{uid}/entities/{city_a}").status_code == 204
    )
    hidden = client.get(f"/api/v1/universes/{uid}/atlas/maps/{map_id}").json()
    assert len(hidden["features"]) == 1
    assert (
        client.post(f"/api/v1/universes/{uid}/entities/{city_a}/restore").status_code
        == 200
    )
    recovered = client.get(f"/api/v1/universes/{uid}/atlas/maps/{map_id}").json()
    assert len(recovered["features"]) == 2
    assert any(
        f["entity_id"] == city_a and f["coordinates"] == [100, 120]
        for f in recovered["features"]
    )


def test_assets_sniffing_headers_and_atlas_background(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _setup_universe(client, tenant.workspace_id)

    # Mismatched PNG bytes -> 415
    bad = client.post(
        f"/api/v1/universes/{uid}/assets",
        files={"file": ("fake.png", b"not a png", "image/png")},
        data={"kind": "reference_art"},
    )
    assert bad.status_code == 415

    # Valid PNG map_illustration
    ok = client.post(
        f"/api/v1/universes/{uid}/assets",
        files={"file": ("map.png", VALID_PNG, "image/png")},
        data={"kind": "map_illustration", "title": "World Chart"},
    )
    assert ok.status_code == 201
    asset_id = ok.json()["id"]

    content = client.get(f"/api/v1/universes/{uid}/assets/{asset_id}/content")
    assert content.status_code == 200
    assert content.headers["x-content-type-options"] == "nosniff"
    assert content.content == VALID_PNG

    # Delete asset
    assert (
        client.delete(f"/api/v1/universes/{uid}/assets/{asset_id}").status_code == 204
    )
    assert client.get(f"/api/v1/universes/{uid}/assets/{asset_id}").status_code == 404


def test_export_and_import_roundtrip_and_dry_run(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _setup_universe(client, tenant.workspace_id)

    w = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "world", "name": "Origin"},
    ).json()["id"]
    c = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "continent", "name": "Northland", "parent_id": w},
    ).json()["id"]
    civ = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "civilization", "name": "Norse"},
    ).json()["id"]
    client.post(
        f"/api/v1/universes/{uid}/relationships",
        json={
            "source_entity_id": civ,
            "target_entity_id": c,
            "relationship_type": "governs",
        },
    )

    exp = client.get(f"/api/v1/universes/{uid}/export")
    assert exp.status_code == 200
    doc = exp.json()
    assert doc["format"] == "narrato.universe"
    assert len(doc["entities"]) == 3
    assert len(doc["relationships"]) == 1

    # Dry run creates nothing
    dry = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes/import?dry_run=true",
        json=doc,
    )
    assert dry.status_code == 200
    assert dry.json()["valid"] is True
    assert (
        client.get(f"/api/v1/workspaces/{tenant.workspace_id}/universes").json()[
            "total"
        ]
        == 1
    )

    # Real import creates a new universe with remapped IDs and suffixed name
    imp = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes/import",
        json=doc,
    )
    assert imp.status_code == 201, imp.text
    new_uid = imp.json()["universe_id"]
    assert new_uid != uid
    assert imp.json()["universe_name"] == "Atlas World (imported)"

    new_entities = client.get(f"/api/v1/universes/{new_uid}/entities").json()["items"]
    assert len(new_entities) == 3
    assert all(e["origin"] == "import" for e in new_entities)
    assert {e["id"] for e in new_entities}.isdisjoint({w, c, civ})
