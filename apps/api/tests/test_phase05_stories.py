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


@pytest.fixture
def scripted(client):
    from app.ai.factory import get_optional_ai_provider
    from tests.test_phase04_ai import Scripted

    p = Scripted()
    client.app.dependency_overrides[get_optional_ai_provider] = lambda: p
    return p


def write(client, url, d, task, **kwargs):
    return client.post(
        url + "/writing",
        json={
            "branch_id": d["branch_id"],
            "expected_version": d["head"]["version"],
            "item_id": d["items"][-1]["id"],
            "task": task,
            **kwargs,
        },
    )


def test_voice_and_context(client, book, scripted):
    _, url, d = book
    scene = d["items"][-1]
    scripted.reply = {"text": "ARI: Aye.", "references": [scene["id"], "fabricated"]}
    answer = write(client, url, d, "dialogue")
    assert answer.is_success, answer.text
    assert len(answer.json()["sources"]) == 1
    assert "Nautical" in scripted.prompt and "Port" in scripted.prompt
    now = client.get(url).json()
    assert now["items"] == d["items"]
    assert change(client, url, d, "accept", source_id=now["notes"][0]["id"]).is_success
    assert client.get(url).json()["items"][-1]["dialogue"] == "ARI: Aye."


def test_rewrite_stale(client, book, scripted):
    _, url, d = book
    scripted.reply = {"text": "lifted"}
    assert write(client, url, d, "rewrite", selection="weighed", start=5).is_success
    proposal = client.get(url).json()["notes"][0]
    assert proposal["proposal"][0]["body"] == "They lifted anchor."
    assert change(client, url, d, "checkpoint", note="before").is_success
    assert (
        change(
            client, url, client.get(url).json(), "accept", source_id=proposal["id"]
        ).status_code
        == 409
    )


def test_provider_failures(client, book, scripted):
    from app.ai.types import AIProviderError

    _, url, d = book
    for reply in (AIProviderError("busy", "unavailable"), {}, {"text": ""}):
        scripted.reply = reply
        assert write(client, url, d, "scene").status_code == 503
    assert client.get(url).json() == d


def test_guardian(client, book, scripted):
    _, url, d = book
    scripted.reply = {
        "issues": [
            dict(
                area="Character",
                severity="low",
                explanation="Check.",
                solution="Motivate.",
                references=[x],
            )
            for x in ("invented", d["items"][-1]["id"])
        ]
    }
    assert write(client, url, d, "guardian").is_success
    notes = client.get(url).json()["notes"]
    assert len(notes) == 1 and notes[0]["evidence"][0]["excerpt"].startswith(
        "They weighed"
    )
    assert change(
        client, url, d, "finding", source_id=notes[0]["id"], decision="intentional"
    ).is_success


def test_large_outline(client, book, scripted):
    _, url, d = book
    base = url.rsplit("/", 1)[0]
    items = d["items"] + [
        dict(title=f"Page {i}", kind="scene", body="old words " * 2000)
        for i in range(100)
    ]
    card = client.post(base, json={"items": items})
    assert card.is_success, card.text
    new = base + "/" + card.json()["id"]
    doc = client.get(new).json()
    scripted.reply = {"beats": [{"title": "Hook", "text": "The first bell."}]}
    assert write(client, new, doc, "blueprint").is_success
    assert len(scripted.prompt) < 24500
    proposal = client.get(new).json()["notes"][0]
    assert change(client, new, doc, "accept", source_id=proposal["id"]).is_success
    assert client.get(new).json()["items"][-1]["title"] == "Hook"


def test_revoked_organization(client, book, tenant_factory):
    import psycopg

    from tests.conftest import DATABASE_SYNC_URL

    tenant, url, d = book
    other = tenant_factory(email="other@studio.local", slug="another")
    with psycopg.connect(DATABASE_SYNC_URL) as conn:
        conn.execute(
            "DELETE FROM workspace_memberships WHERE user_id=%s", (tenant.user_id,)
        )
        conn.execute(
            "DELETE FROM organization_memberships WHERE user_id=%s", (tenant.user_id,)
        )
        conn.execute(
            "INSERT INTO organization_memberships (organization_id,user_id,role) VALUES (%s,%s,'owner')",
            (other.organization_id, tenant.user_id),
        )
    assert client.get(url).status_code == 404
    assert client.get(url + "/versions/" + d["head"]["id"]).status_code == 404
    assert change(client, url, d, "approve").status_code == 404
    assert write(client, url, d, "question").status_code == 404


def test_order_and_chronology(client, book):
    _, url, d = book
    scene = d["items"][-1]
    line = {"kind": "timeline", "title": "Before the flood", "id": str(uuid4())}

    def save(action="save", **kwargs):
        doc = client.get(url).json()
        response = change(client, url, doc, action, **kwargs)
        assert response.is_success, response.text
        return client.get(url).json()

    save(item=line)
    save(item={**scene, "moment": 1, "timeline_id": line["id"]})
    newer = {
        **scene,
        "id": str(uuid4()),
        "title": "Other",
        "moment": 2,
        "timeline_id": line["id"],
    }
    now = save(item=newer)
    ids = [i["id"] for i in now["items"]]
    ids[2], ids[-1] = ids[-1], ids[2]
    now = save("order", order=ids)
    assert now["items"][2]["parent_id"] == scene["parent_id"]
    assert write(client, url, now, "guardian").is_success
    assert {n["area"] for n in client.get(url).json()["notes"]} == {
        "Repetition",
        "Chronology",
    }
    now = save(item={**newer, "intentional": "Deliberate echo"})
    assert write(client, url, now, "guardian").json()["text"].startswith("0 findings")


@pytest.mark.parametrize("blocked", [1, 2])
def test_writing_quota(client, book, scripted, monkeypatch, blocked):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    _, url, doc = book
    hit = AsyncMock(
        side_effect=[
            SimpleNamespace(allowed=n != blocked, retry_after_s=37) for n in (1, 2)
        ]
    )
    monkeypatch.setattr(client.app.state, "rate_limiter", SimpleNamespace(hit=hit))
    assert write(client, url, doc, "alternative").status_code == 422
    hit.assert_not_awaited()

    def unexpected_scan(items):
        pytest.fail("No continuity scan after quota rejection")

    monkeypatch.setattr("app.stories.intelligence.scan", unexpected_scan)
    response = write(client, url, doc, "guardian")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "37"
    assert hit.await_count == blocked


def test_single_restore_after_location_deleted(client, book):
    _, url, doc = book
    scene = doc["items"][-1]
    assert change(client, url, doc, "save", item={**scene, "locations": []}).is_success
    base = url.split("/stories/")[0]
    assert client.delete(base + "/entities/" + scene["locations"][0]).is_success
    current = client.get(url).json()
    assert not change(client, url, current, "save", item=scene).is_success
    assert change(
        client,
        url,
        current,
        "restore",
        source_id=doc["head"]["id"],
        item_id=scene["id"],
    ).is_success
    assert client.get(url).json()["items"][-1] == scene
