"""Character Intelligence records: persistence, history, isolation and permissions."""

import struct
import zlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from tests.conftest import DATABASE_SYNC_URL, Tenant


def png() -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\x10\x20\x30"))
        + chunk(b"IEND", b"")
    )


def make_universe(client: TestClient, tenant: Tenant, name: str = "Mythos") -> str:
    res = client.post(
        f"/api/v1/workspaces/{tenant.workspace_id}/universes",
        json={
            "name": name,
            "genre": "fantasy",
            "universe_type": "original",
            "primary_language": "en",
        },
    )
    assert res.status_code == 201, res.text
    return f"/api/v1/universes/{res.json()['id']}"


def make_character(client: TestClient, base: str, name: str, **extra: Any) -> dict:
    res = client.post(f"{base}/characters", json={"name": name, **extra})
    assert res.status_code == 201, res.text
    return res.json()


def make_entity(
    client: TestClient, base: str, kind: str, name: str, **extra: Any
) -> str:
    res = client.post(
        f"{base}/entities", json={"entity_type": kind, "name": name, **extra}
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def set_role(tenant: Tenant, role: str) -> None:
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            "UPDATE organization_memberships SET role = %s WHERE user_id = %s",
            (role, tenant.user_id),
        )


@pytest.fixture
def world(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> tuple[Tenant, str]:
    tenant = tenant_factory()
    return tenant, make_universe(client, tenant)


def test_profile_persists_versions_conflicts_and_reverts(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    mira = make_character(
        client,
        base,
        "Mira",
        identity={"character_type": "protagonist", "nature": "hybrid"},
        dimensions={"trust": {"level": 20, "under_pressure": "Trusts nobody"}},
    )
    url = f"{base}/characters/{mira['entity']['id']}"
    assert mira["profile"]["version"] == 1
    patch = {"expected_version": 1, "personality": {"fears": ["Deep water"]}}
    assert client.patch(f"{url}/profile", json=patch).json()["version"] == 2
    assert client.patch(f"{url}/profile", json=patch).status_code == 409

    loaded = client.get(url).json()["profile"]
    assert loaded["personality"]["fears"] == ["Deep water"]
    assert loaded["dimensions"]["trust"]["level"] == 20

    assert client.post(f"{url}/versions/1/revert").json()["version"] == 3
    assert client.get(url).json()["profile"]["personality"]["fears"] is None
    assert [v["version"] for v in client.get(f"{url}/versions").json()] == [3, 2, 1]

    card = client.get(f"{base}/characters").json()[0]
    assert (card["character_type"], card["nature"]) == ("protagonist", "hybrid")


def test_concurrent_profile_edits_keep_exactly_one(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    url = f"{base}/characters/{make_character(client, base, 'Mira')['entity']['id']}"

    def edit(n: int) -> int:
        return client.patch(
            f"{url}/profile",
            json={"expected_version": 1, "identity": {"occupation": f"Job {n}"}},
        ).status_code

    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(edit, range(4)))
    assert codes == [200, 409, 409, 409]


def test_characters_from_world_forge_open_as_dossiers(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    cid = make_entity(client, base, "character", "Old Stub")
    dossier = client.get(f"{base}/characters/{cid}").json()
    assert dossier["profile"]["version"] == 1
    url = f"{base}/characters/{cid}"
    client.patch(
        f"{url}/profile",
        json={"expected_version": 1, "identity": {"occupation": "Thief"}},
    )
    assert [v["version"] for v in client.get(f"{url}/versions").json()] == [2, 1]
    assert client.post(f"{url}/versions/1/revert").status_code == 200
    assert client.get(url).json()["profile"]["identity"]["occupation"] is None
    world_id = make_entity(client, base, "world", "Vespera")
    assert client.get(f"{base}/characters/{world_id}").status_code == 404


def test_invalid_records_are_rejected(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    cid = make_character(client, base, "Mira")["entity"]["id"]
    world_id = make_entity(client, base, "world", "Vespera")
    url = f"{base}/characters/{cid}"
    memory = {"title": "Fire", "content": "The house burned", "category": "childhood"}
    cases: list[tuple[str, dict]] = [
        ("memories", {**memory, "category": "nope"}),
        ("memories", {**memory, "content": ""}),
        ("memories", {**memory, "event_entity_id": world_id}),
        ("arcs", {"title": "Fall", "kind": "custom"}),
    ]
    for path, body in cases:
        assert client.post(f"{url}/{path}", json=body).status_code == 422, body
    assert (
        client.post(f"{base}/characters", json={"name": "X", "identity": {"nope": 1}})
    ).status_code == 422
    assert client.post(f"{base}/characters", json={"name": "mira"}).status_code == 409


def test_memories_link_to_history_and_places(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    url = f"{base}/characters/{make_character(client, base, 'Mira')['entity']['id']}"
    event = make_entity(client, base, "historical_event", "The Fall", sort_key=10)
    place = make_entity(client, base, "world", "Vespera")
    body = {
        "title": "Father's betrayal",
        "content": "He opened the gate",
        "category": "family",
        "truth_status": "false_memory",
        "actual_truth": "He was forced",
        "event_entity_id": event,
        "location_entity_id": place,
    }
    made = client.post(f"{url}/memories", json=body).json()
    assert client.get(url).json()["memories"][0]["actual_truth"] == "He was forced"
    update = {**body, "title": "The gate", "expected_version": 1}
    assert (
        client.put(f"{url}/memories/{made['id']}", json=update).json()["version"] == 2
    )
    assert client.put(f"{url}/memories/{made['id']}", json=update).status_code == 409
    assert client.delete(f"{url}/memories/{made['id']}").status_code == 204
    assert client.get(url).json()["memories"] == []


def test_relationship_sides_and_history(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    a = make_character(client, base, "Mira")["entity"]["id"]
    b = make_character(client, base, "Joss")["entity"]["id"]
    outsider = make_character(client, base, "Outsider")["entity"]["id"]
    rel = client.post(
        f"{base}/relationships",
        json={
            "source_entity_id": a,
            "target_entity_id": b,
            "relationship_type": "friendship",
        },
    )
    assert rel.status_code == 201, rel.text
    rid = rel.json()["id"]
    sides = f"{base}/character-relations/{rid}/perspectives"
    assert (
        client.put(f"{sides}/{a}", json={"perceived_as": "Friend"}).status_code == 200
    )
    assert (
        client.put(f"{sides}/{b}", json={"perceived_as": "Rival", "trust": 12})
    ).status_code == 200
    assert client.put(f"{sides}/{b}", json={"trust": 1}).status_code == 409
    assert client.put(f"{sides}/{outsider}", json={}).status_code == 404
    assert client.put(f"{sides}/{a}", json={"trust": 101}).status_code == 422
    event = client.post(
        f"{base}/character-relations/{rid}/events",
        json={"title": "The duel", "status_after": "Estranged"},
    )
    assert event.status_code == 201
    relation = client.get(f"{base}/characters/{b}").json()["relations"][0]
    assert {p["perceived_as"] for p in relation["perspectives"]} == {"Friend", "Rival"}
    assert relation["events"][0]["status_after"] == "Estranged"


def test_arc_states_remember_the_profile_at_the_time(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    made = make_character(client, base, "Mira", identity={"occupation": "Thief"})
    other = make_character(client, base, "Joss")
    url = f"{base}/characters/{made['entity']['id']}"
    arc = client.post(
        f"{url}/arcs", json={"title": "Rise", "kind": "redemption"}
    ).json()
    state = {"arc_id": arc["id"], "kind": "origin", "position": 0, "title": "Alleys"}
    assert client.post(f"{url}/states", json=state).status_code == 201
    client.patch(
        f"{url}/profile",
        json={"expected_version": 1, "identity": {"occupation": "Captain"}},
    )
    saved = client.get(url).json()["arcs"][0]["states"][0]
    assert saved["profile_snapshot"]["identity"]["occupation"] == "Thief"
    foreign = f"{base}/characters/{other['entity']['id']}/states"
    assert client.post(foreign, json=state).status_code == 404


def test_variants_never_change_the_original(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    made = make_character(client, base, "Mira", identity={"occupation": "Thief"})
    url = f"{base}/characters/{made['entity']['id']}"
    client.post(
        f"{url}/memories",
        json={"title": "Fire", "content": "It burned", "category": "childhood"},
    )
    variant = client.post(
        f"{url}/variants",
        json={"name": "Mira the Hollow", "kind": "corrupted", "divergence": "She fell"},
    ).json()
    vurl = f"{base}/characters/{variant['entity']['id']}"
    assert variant["variant_of"]["original_name"] == "Mira"
    assert variant["memories"][0]["title"] == "Fire"
    client.patch(
        f"{vurl}/profile",
        json={"expected_version": 1, "identity": {"occupation": "Tyrant"}},
    )
    client.delete(f"{vurl}/memories/{variant['memories'][0]['id']}")
    original = client.get(url).json()
    assert original["profile"]["identity"]["occupation"] == "Thief"
    assert len(original["memories"]) == 1
    assert original["variants"][0]["name"] == "Mira the Hollow"


def test_only_one_approved_primary_reference(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    cid = make_character(client, base, "Mira")["entity"]["id"]
    url = f"{base}/characters/{cid}"
    for _ in range(2):
        asset = client.post(
            f"{base}/assets",
            files={"file": ("a.png", png(), "image/png")},
            data={"kind": "reference_art"},
        )
        assert asset.status_code == 201, asset.text
        ref = client.post(
            f"{url}/references",
            json={"asset_id": asset.json()["id"], "slot": "primary"},
        ).json()
        assert ref["approved"] is False
        done = client.post(
            f"{url}/references/{ref['id']}/approval",
            json={"expected_version": 1, "approved": True},
        )
        assert done.status_code == 200, done.text
    slots = [r["slot"] for r in client.get(url).json()["references"]]
    assert sorted(slots) == ["alternate", "primary"]
    card = client.get(f"{base}/characters").json()[0]
    assert card["primary_asset_id"] == asset.json()["id"]


def test_other_studios_see_nothing(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    base = make_universe(client, tenant)
    cid = make_character(client, base, "Mira")["entity"]["id"]
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        for table in ("workspace_memberships", "organization_memberships"):
            connection.execute(
                f"DELETE FROM {table} WHERE user_id = %s", (tenant.user_id,)
            )
    for path in ("/characters", f"/characters/{cid}", "/character-relations"):
        assert client.get(base + path).status_code == 404
    assert client.post(f"{base}/characters", json={"name": "X"}).status_code == 404


def test_records_cannot_cross_universes(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    tenant, base = world
    other = make_universe(client, tenant, "Elsewhere")
    cid = make_character(client, base, "Mira")["entity"]["id"]
    foreign_event = make_entity(client, other, "historical_event", "War", sort_key=1)
    assert client.get(f"{other}/characters/{cid}").status_code == 404
    res = client.post(
        f"{base}/characters/{cid}/memories",
        json={
            "title": "War",
            "content": "I was there",
            "category": "life_event",
            "event_entity_id": foreign_event,
        },
    )
    assert res.status_code == 404


def test_roles_limit_what_people_can_do(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    tenant, base = world
    cid = make_character(client, base, "Mira")["entity"]["id"]
    url = f"{base}/characters/{cid}"
    memory = {"title": "Fire", "content": "It burned", "category": "childhood"}

    set_role(tenant, "writer")
    assert client.post(f"{url}/memories", json=memory).status_code == 201
    canon = {**memory, "truth_status": "canon"}
    assert client.post(f"{url}/memories", json=canon).status_code == 403

    set_role(tenant, "viewer")
    assert client.get(url).status_code == 200
    assert client.post(f"{url}/memories", json=memory).status_code == 403
    assert (
        client.patch(f"{url}/profile", json={"expected_version": 1}).status_code == 403
    )


def test_a_writers_variant_cannot_carry_canon_memories(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    tenant, base = world
    url = f"{base}/characters/{make_character(client, base, 'Mira')['entity']['id']}"
    memory = {"title": "Fire", "content": "It burned", "category": "childhood"}
    client.post(f"{url}/memories", json={**memory, "truth_status": "canon"})
    body = {"name": "Copy", "kind": "future"}
    kept = client.post(f"{url}/variants", json=body).json()
    assert kept["memories"][0]["truth_status"] == "canon"
    set_role(tenant, "writer")
    copy = client.post(f"{url}/variants", json={**body, "name": "Copy 2"}).json()
    assert copy["memories"][0]["truth_status"] == "unverified"
