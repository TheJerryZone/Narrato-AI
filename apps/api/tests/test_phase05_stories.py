from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from tests.test_phase04_characters import (
    make_character,
    make_entity,
    make_universe,
    set_role,
)


@pytest.fixture
def book(client, tenant_factory):
    tenant = tenant_factory()
    base = make_universe(client, tenant)
    hero = make_character(client, base, "Ari", voice={"vocabulary": "Nautical"})[
        "entity"
    ]["id"]
    port = make_entity(client, base, "world", "Port")
    chapter = str(uuid4())
    items = [
        dict(
            kind="brief",
            title="A Sail",
            settings={"format": "Opera"},
            characters=[hero],
        ),
        dict(kind="chapter", title="I", id=chapter),
        dict(
            kind="scene",
            title="Farewell",
            parent_id=chapter,
            characters=[hero],
            locations=[port],
            body="They weighed anchor.",
        ),
    ]
    r = client.post(base + "/stories", json={"items": items})
    assert r.status_code == 201, r.text
    url = base + "/stories/" + r.json()["id"]
    return tenant, url, client.get(url).json()


def change(client, url, doc, action, **kwargs):
    return client.post(
        url + "/changes",
        json={
            "branch_id": doc["branch_id"],
            "expected_version": doc["head"]["version"],
            "action": action,
            **kwargs,
        },
    )


def test_branches_review_and_recovery(client, book):
    _, url, d = book
    scene = d["items"][-1]
    sid = scene["id"]
    assert change(client, url, d, "approve", item_id=sid).is_success
    assert change(client, url, d, "comment", item_id=sid, note="Test").is_success
    fork = change(client, url, d, "fork", note="What if?").json()["branch_id"]

    def read():
        return client.get(url, params={"branch_id": fork}).json()

    assert read()["notes"] == []
    assert change(
        client, url, read(), "save", item={**scene, "body": "Another"}
    ).is_success
    assert client.get(url).json()["items"][-1] == scene
    assert change(
        client, url, d, "merge", source_id=read()["head"]["id"], item_id=sid
    ).is_success
    now = client.get(url).json()
    assert now["items"][-1]["body"] == "Another"
    assert {n["version"] for n in now["notes"]} == {1}
    assert change(client, url, now, "restore", source_id=d["head"]["id"]).is_success
    assert client.get(url).json()["items"][-1] == scene
    assert change(client, url, read(), "promote").is_success
    assert client.get(url).json()["branch_id"] == fork
    assert change(client, url, read(), "abandon").status_code == 422


def test_stale_concurrent(client, book):
    _, url, d = book
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda t: (
                    change(
                        client, url, d, "save", item={**d["items"][-1], "body": t}
                    ).status_code
                ),
                ["one", "two"],
            )
        )
    assert sorted(results) == [200, 409]


def test_isolation_review(client, book):
    tenant, url, d = book
    other = make_universe(client, tenant, "Other")
    assert client.get(other + "/stories/" + url.split("/")[-1]).status_code == 404
    other_id = make_character(client, other, "Other")["entity"]["id"]
    scene = d["items"][-1]
    assert (
        change(
            client, url, d, "save", item={**scene, "characters": [other_id]}
        ).status_code
        == 422
    )
    assert (
        change(client, url, d, "remove", item_id=scene["parent_id"]).status_code == 422
    )
    set_role(tenant, "viewer")
    assert change(client, url, d, "comment", note="No").status_code == 403
    set_role(tenant, "reviewer")
    assert change(
        client, url, d, "suggest", item_id=scene["id"], item={**scene, "body": "Review"}
    ).is_success
    assert change(client, url, d, "save", item=scene).status_code == 403
    proposal = client.get(url).json()["notes"][0]
    set_role(tenant, "writer")
    assert change(client, url, d, "accept", source_id=proposal["id"]).status_code == 403
    set_role(tenant, "owner")
    assert change(client, url, d, "accept", source_id=proposal["id"]).is_success
    assert client.get(url).json()["items"][-1]["body"] == "Review"
