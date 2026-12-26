"""Character AI: approval gates, provenance, staleness, images and transfer."""

import asyncio
import base64
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.factory import get_ai_provider, get_optional_ai_provider
from app.ai.gemini import _sanitize_gemini_schema
from app.ai.images import (
    GeminiImageProvider,
    GeneratedImage,
    ReferenceImage,
    get_image_provider,
)
from app.ai.types import AIProviderError, CompletionRequest, CompletionResult
from tests.conftest import Tenant
from tests.test_phase04_characters import (
    make_character,
    make_entity,
    make_universe,
    png,
    set_role,
)


class Scripted:
    name = "fake"
    default_model = "fake-1"

    def __init__(self) -> None:
        self.reply: dict | Exception = {}
        self.prompt = ""

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        self.prompt = request.messages[0].content
        if isinstance(self.reply, Exception):
            raise self.reply
        return CompletionResult(json.dumps(self.reply), "fake", "fake-1", 10, 20)


@pytest.fixture
def world(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> tuple[Tenant, str]:
    tenant = tenant_factory()
    return tenant, make_universe(client, tenant)


@pytest.fixture
def ai(client: TestClient) -> Any:
    provider = Scripted()
    overrides = client.app.dependency_overrides  # type: ignore[attr-defined]
    overrides[get_ai_provider] = lambda: provider
    overrides[get_optional_ai_provider] = lambda: provider
    yield provider
    overrides.pop(get_ai_provider, None)
    overrides.pop(get_optional_ai_provider, None)


def approve(client: TestClient, base: str, sid: str, **body: Any) -> httpx.Response:
    return client.post(f"{base}/ai/suggestions/{sid}/approve", json=body)


def test_concept_becomes_a_full_character_only_after_approval(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    ai.reply = {
        "name": "Ilse",
        "summary": "A tide clerk",
        "identity": {"occupation": "Clerk", "nature": "not-a-nature"},
        "dimensions": {"trust": {"level": 400}},
        "personality": {"secrets": ["She sold the tide tables"]},
    }
    res = client.post(f"{base}/character-concepts", json={"instruction": "a clerk"})
    assert res.status_code == 201, res.text
    assert client.get(f"{base}/characters").json() == []
    assert approve(client, base, res.json()["suggestions"][0]["id"]).status_code == 200
    card = client.get(f"{base}/characters").json()[0]
    profile = client.get(f"{base}/characters/{card['id']}").json()["profile"]
    assert profile["identity"]["occupation"] == "Clerk"
    assert profile["identity"]["nature"] is None
    assert profile["dimensions"]["trust"]["level"] == 100


def test_section_suggestion_merges_and_goes_stale(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    made = make_character(client, base, "Mira", personality={"habits": ["Hums"]})
    url = f"{base}/characters/{made['entity']['id']}"
    ai.reply = {"values": {"fears": ["Deep water"]}, "rationale": "Fits"}
    body = {"task": "section", "focus": "personality"}
    first = client.post(f"{url}/develop", json=body).json()["suggestions"][0]
    second = client.post(f"{url}/develop", json=body).json()["suggestions"][0]
    assert client.get(url).json()["profile"]["version"] == 1
    assert approve(client, base, first["id"]).status_code == 200
    personality = client.get(url).json()["profile"]["personality"]
    assert (personality["fears"], personality["habits"]) == (["Deep water"], ["Hums"])
    stale = approve(client, base, second["id"])
    assert stale.json()["error"]["code"] == "suggestion_stale"
    versions = client.get(f"{url}/versions").json()
    assert versions[0]["source"] == "ai_suggestion"


def test_dimension_suggestion_keeps_text_it_did_not_mention(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    trust = {"level": 20, "expression": "Counts exits", "under_pressure": "Runs"}
    made = make_character(client, base, "Mira", dimensions={"trust": trust})
    url = f"{base}/characters/{made['entity']['id']}"
    ai.reply = {"values": {"trust": {"level": 60}}}
    body = {"task": "section", "focus": "dimensions"}
    sug = client.post(f"{url}/develop", json=body).json()["suggestions"][0]
    assert approve(client, base, sug["id"]).status_code == 200
    stored = client.get(url).json()["profile"]["dimensions"]["trust"]
    assert stored == {**trust, "level": 60}


def test_edited_approval_cannot_redirect_to_another_character(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    mira = make_character(client, base, "Mira")["entity"]["id"]
    joss = make_character(client, base, "Joss")["entity"]["id"]
    ai.reply = {"values": {"occupation": "Thief"}}
    sug = client.post(
        f"{base}/characters/{mira}/develop",
        json={"task": "section", "focus": "identity"},
    ).json()["suggestions"][0]
    approve(client, base, sug["id"], edited_payload={"character_id": joss})
    joss_profile = client.get(f"{base}/characters/{joss}").json()["profile"]
    mira_profile = client.get(f"{base}/characters/{mira}").json()["profile"]
    assert joss_profile["identity"]["occupation"] is None
    assert mira_profile["identity"]["occupation"] == "Thief"


def test_backstory_arc_and_relationship_suggestions(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    mira = make_character(client, base, "Mira")["entity"]["id"]
    url = f"{base}/characters/{mira}"
    alone = client.post(f"{url}/develop", json={"task": "relationships"})
    assert alone.status_code == 422
    joss = make_character(client, base, "Joss")["entity"]["id"]
    place = make_entity(client, base, "world", "Vespera")

    def run(task: str, reply: dict) -> list[dict]:
        ai.reply = reply
        res = client.post(f"{url}/develop", json={"task": task})
        assert res.status_code == 201, res.text
        return res.json()["suggestions"]

    memory = {
        "title": "Flood",
        "content": "She let go",
        "category": "childhood",
        "truth_status": "false_memory",
        "actual_truth": "He let go",
        "event_id": place,
        "location_id": place,
    }
    proposals = run("backstory", {"memories": [memory, {"title": "broken"}]})
    assert len(proposals) == 1
    proposals += run(
        "arc",
        {
            "title": "Undertow",
            "kind": "tragedy",
            "states": [{"kind": "origin", "title": "Shore"}],
        },
    )
    proposals += run(
        "relationships",
        {
            "relationships": [
                {
                    "other_id": joss,
                    "relationship_type": "betrayal",
                    "own_view": "He deserved it",
                    "own_trust": 5,
                    "other_view": "She is still my sister",
                    "other_trust": 80,
                },
                {"other_id": place, "relationship_type": "friendship"},
            ]
        },
    )
    assert len(proposals) == 3
    empty = client.get(url).json()
    assert not (empty["memories"] or empty["arcs"] or empty["relations"])
    batch = client.post(
        f"{base}/ai/suggestions/approve-batch",
        json={"suggestion_ids": [p["id"] for p in proposals]},
    )
    assert batch.status_code == 200, batch.text
    done = client.get(url).json()
    saved = done["memories"][0]
    assert saved["location_entity_id"] == place
    assert saved["event_entity_id"] is None
    assert saved["truth_status"] == "false_memory"
    assert done["arcs"][0]["states"][0]["title"] == "Shore"
    trust = {
        p["character_id"]: p["trust"] for p in done["relations"][0]["perspectives"]
    }
    assert trust == {mira: 5, joss: 80}


def test_answers_never_present_uncited_claims_as_fact(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    made = make_character(client, base, "Mira", personality={"secrets": ["A twin"]})
    cid = made["entity"]["id"]
    url = f"{base}/characters/{cid}"
    client.post(
        f"{url}/memories",
        json={
            "title": "Gate",
            "content": "Father opened it",
            "category": "family",
            "truth_status": "false_memory",
            "actual_truth": "He was forced",
        },
    )
    ai.reply = {
        "parts": [
            {"kind": "secret", "text": "She has a twin", "reference_ids": [cid]},
            {"kind": "fact", "text": "She is a queen", "reference_ids": ["made-up"]},
        ]
    }
    res = client.post(f"{url}/ask", json={"question": "What is she hiding?"})
    parts = res.json()["parts"]
    assert [p["kind"] for p in parts] == ["secret", "ai_suggestion"]
    assert parts[0]["references"][0]["name"] == "Mira"
    assert "FALSE MEMORY" in ai.prompt
    assert "He was forced" in ai.prompt


@pytest.mark.parametrize(
    ("truth_status", "what_happened", "expected"),
    [
        ("canon", False, "fact"),
        ("false_memory", False, "belief"),
        ("false_memory", True, "fact"),
        ("belief", False, "belief"),
        ("secret", True, "secret"),
        ("unverified", True, "unapproved"),
    ],
)
def test_answers_are_only_as_certain_as_the_memory_they_cite(
    client: TestClient,
    world: tuple[Tenant, str],
    ai: Scripted,
    truth_status: str,
    what_happened: bool,
    expected: str,
) -> None:
    _, base = world
    cid = make_character(client, base, "Mira")["entity"]["id"]
    url = f"{base}/characters/{cid}"
    memory = client.post(
        f"{url}/memories",
        json={
            "title": "River",
            "content": "A dragon saved her",
            "category": "childhood",
            "truth_status": truth_status,
            "actual_truth": "A ferryman saved her",
        },
    )
    assert memory.status_code == 201, memory.text
    ai.reply = {
        "parts": [
            {
                "kind": "fact",
                "text": "Saved from the river",
                "what_happened": what_happened,
                "reference_ids": [cid, memory.json()["id"]],
            }
        ]
    }
    res = client.post(f"{url}/ask", json={"question": "Who saved her?"})
    assert [p["kind"] for p in res.json()["parts"]] == [expected]


def test_dialogue_and_scenes_wait_for_approval(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    tenant, base = world
    mira = make_character(client, base, "Mira")["entity"]["id"]
    joss = make_character(client, base, "Joss")["entity"]["id"]
    outsider = make_character(client, base, "Outsider")["entity"]["id"]
    ai.reply = {"lines": [{"line": "Not tonight."}]}
    sample = client.post(
        f"{base}/characters/{mira}/dialogue", json={"situation": "Refusing a toast"}
    ).json()[0]
    assert (sample["approved"], sample["origin"]) == (False, "ai")

    ai.reply = {
        "transcript": [
            {"speaker_id": mira, "line": "You came."},
            {"speaker_id": outsider, "line": "Me too"},
        ],
        "outcome": "A truce",
    }
    body = {
        "participant_ids": [mira, joss],
        "scenario": "They meet at the gate",
        "knowledge": {joss: "Mira lied"},
    }
    scene = client.post(f"{base}/interactions", json=body)
    assert scene.status_code == 201, scene.text
    assert len(scene.json()["transcript"]) == 1
    assert scene.json()["approved"] is False
    assert "Joss knows: Mira lied" in ai.prompt
    for bad in (
        {**body, "participant_ids": [mira]},
        {**body, "participant_ids": [mira, mira]},
        {**body, "knowledge": {outsider: "x"}},
    ):
        assert client.post(f"{base}/interactions", json=bad).status_code == 422

    approval = f"{base}/interactions/{scene.json()['id']}/approval"
    set_role(tenant, "writer")
    vote = {"expected_version": 1, "approved": True}
    assert client.post(approval, json=vote).status_code == 403
    set_role(tenant, "owner")
    assert client.post(approval, json=vote).json()["approved"] is True
    assert client.post(approval, json=vote).status_code == 409


def test_guardian_checks_records_and_applies_accepted_fix(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    made = make_character(client, base, "Mira", appearance={"eyes": "Blue"})
    url = f"{base}/characters/{made['entity']['id']}"
    event = make_entity(client, base, "historical_event", "The Fall", sort_key=10)
    client.post(
        f"{url}/memories",
        json={
            "title": "The Fall",
            "content": "I saw it",
            "category": "life_event",
            "sort_key": 50,
            "event_entity_id": event,
        },
    )
    ai.reply = AIProviderError("ai_provider_unavailable", "down")
    offline = client.post(f"{url}/consistency-reports", json={})
    assert offline.status_code == 201, offline.text
    assert offline.json()["ai_checked"] is False
    assert offline.json()["findings"][0]["area"] == "historical_events"

    ai.reply = {
        "findings": [
            {
                "area": "appearance",
                "severity": "high",
                "summary": "Eyes differ",
                "quote": "her green eyes",
                "correction": "Pick one",
                "change_section": "appearance",
                "change_field": "eyes",
                "change_value": "Green",
            }
        ]
    }
    report = client.post(
        f"{url}/consistency-reports", json={"source_text": "She raised her green eyes."}
    ).json()
    found = next(f for f in report["findings"] if f["area"] == "appearance")
    assert {"quote": "her green eyes"} in found["evidence"]
    assert client.get(url).json()["profile"]["appearance"]["eyes"] == "Blue"
    resolve = f"{url}/findings/{found['id']}/resolve"
    accept = {"status": "accepted", "apply_change": True}
    assert client.post(resolve, json=accept).status_code == 200
    assert client.get(url).json()["profile"]["appearance"]["eyes"] == "Green"
    assert client.post(resolve, json=accept).status_code == 409
    other = report["findings"][0]
    done = client.post(
        f"{url}/findings/{other['id']}/resolve",
        json={"status": "intentional", "note": "She lies about it"},
    )
    assert done.json()["status"] == "intentional"


def test_without_a_provider_ai_is_unavailable_but_guardian_still_runs(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    url = f"{base}/characters/{make_character(client, base, 'Mira')['entity']['id']}"
    ask = client.post(f"{url}/ask", json={"question": "Why?"})
    assert ask.json()["error"]["code"] == "ai_unavailable"
    assert client.post(f"{url}/images", json={"slot": "face"}).status_code == 503
    assert client.post(f"{url}/consistency-reports", json={}).status_code == 201
    assert client.get("/api/v1/ai/status").json()["image_available"] is False


def test_image_generation_uses_approved_references_only(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    made = make_character(client, base, "Mira", appearance={"eyes": "Grey"})
    url = f"{base}/characters/{made['entity']['id']}"
    seen: list[list[ReferenceImage]] = []
    prompts: list[str] = []

    class FakeImages:
        name = "fake"
        model = "fake-image"
        error: AIProviderError | None = None

        async def generate(
            self, prompt: str, references: list[ReferenceImage]
        ) -> GeneratedImage:
            if self.error:
                raise self.error
            seen.append(references)
            prompts.append(prompt)
            return GeneratedImage(png(), "image/png")

    provider = FakeImages()
    client.app.dependency_overrides[get_image_provider] = lambda: provider  # type: ignore[attr-defined]
    try:
        first = client.post(
            f"{url}/images", json={"slot": "primary", "instructions": "Red cloak"}
        )
        assert first.status_code == 201, first.text
        ref = first.json()
        assert ref["approved"] is False
        body = {"slot": "outfit", "reference_ids": [ref["id"]]}
        assert client.post(f"{url}/images", json=body).status_code == 422
        saved = client.put(
            f"{url}/references/{ref['id']}",
            json={
                "asset_id": ref["asset_id"],
                "slot": "primary",
                "generation_instructions": "Keep the scar",
                "expected_version": 1,
            },
        )
        assert saved.status_code == 200, saved.text
        client.post(
            f"{url}/references/{ref['id']}/approval",
            json={"expected_version": 2, "approved": True},
        )
        assert client.post(f"{url}/images", json=body).status_code == 201
        assert seen[-1][0].data == png()
        assert "attached image 1: Keep the scar" in prompts[-1]
        assert "Red cloak" not in prompts[-1]
        provider.error = AIProviderError("ai_quota_exceeded", "No quota")
        refused = client.post(f"{url}/images", json={"slot": "face"})
        assert refused.json()["error"]["code"] == "ai_quota_exceeded"
        status = client.get("/api/v1/ai/status").json()
        assert status["image_last_error"] == "No quota"
    finally:
        client.app.dependency_overrides.pop(get_image_provider)  # type: ignore[attr-defined]


def test_gemini_image_request_shape_and_quota_error() -> None:
    sent: list[dict] = []

    def reply(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        if len(sent) > 1:
            return httpx.Response(429, json={})
        inline = {"mimeType": "image/png", "data": base64.b64encode(png()).decode()}
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"inlineData": inline}]}}]}
        )

    provider = GeminiImageProvider(
        api_key="k", model="m", timeout_s=5, transport=httpx.MockTransport(reply)
    )
    image = asyncio.run(provider.generate("p", [ReferenceImage(b"ref", "image/png")]))
    assert image.data == png()
    parts = sent[0]["contents"][0]["parts"]
    assert base64.b64decode(parts[0]["inlineData"]["data"]) == b"ref"
    with pytest.raises(AIProviderError) as caught:
        asyncio.run(provider.generate("p", []))
    assert caught.value.code == "ai_quota_exceeded"


def test_characters_survive_export_and_import(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    tenant, base = world
    made = make_character(client, base, "Mira", identity={"occupation": "Thief"})
    mira = made["entity"]["id"]
    url = f"{base}/characters/{mira}"
    joss = make_character(client, base, "Joss")["entity"]["id"]
    place = make_entity(client, base, "world", "Vespera")
    client.post(
        f"{url}/memories",
        json={
            "title": "Flood",
            "content": "x",
            "category": "childhood",
            "truth_status": "canon",
            "location_entity_id": place,
        },
    )
    arc = client.post(f"{url}/arcs", json={"title": "Rise", "kind": "revenge"}).json()
    client.post(
        f"{url}/states",
        json={"arc_id": arc["id"], "kind": "origin", "position": 0, "title": "Start"},
    )
    rel = client.post(
        f"{base}/relationships",
        json={
            "source_entity_id": mira,
            "target_entity_id": joss,
            "relationship_type": "friendship",
        },
    ).json()["id"]
    client.put(
        f"{base}/character-relations/{rel}/perspectives/{joss}", json={"trust": 9}
    )
    client.post(f"{url}/variants", json={"name": "Old Mira", "kind": "future"})
    ai.reply = {"transcript": [{"speaker_id": mira, "line": "Hello"}]}
    client.post(
        f"{base}/interactions",
        json={"participant_ids": [mira, joss], "scenario": "Meeting"},
    )

    doc = client.get(f"{base}/export").json()
    target = f"/api/v1/workspaces/{tenant.workspace_id}/universes/import"
    broken = json.loads(json.dumps(doc))
    broken["characters"]["dossiers"][0]["memories"][0]["location_entity_id"] = joss
    report = client.post(f"{target}?dry_run=true", json=broken).json()
    assert report["valid"] is False
    legacy = {k: v for k, v in doc.items() if k != "characters"}
    assert client.post(f"{target}?dry_run=true", json=legacy).json()["valid"] is True

    imported = client.post(target, json=doc)
    assert imported.status_code == 201, imported.text
    copy = f"/api/v1/universes/{imported.json()['universe_id']}"
    ids = {c["name"]: c["id"] for c in client.get(f"{copy}/characters").json()}
    assert ids["Mira"] != mira
    restored = client.get(f"{copy}/characters/{ids['Mira']}").json()
    assert restored["profile"]["identity"]["occupation"] == "Thief"
    assert restored["memories"][0]["truth_status"] == "canon"
    assert restored["arcs"][0]["states"][0]["profile_snapshot"]["identity"]
    assert restored["relations"][0]["perspectives"][0]["trust"] == 9
    assert restored["variants"][0]["name"] == "Old Mira"
    scene = client.get(f"{copy}/interactions").json()[0]
    assert scene["transcript"][0]["speaker_id"] == ids["Mira"]


def test_export_survives_deleted_links_and_cast(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    tenant, base = world
    mira = make_character(client, base, "Mira")["entity"]["id"]
    place = make_entity(client, base, "world", "Vespera")
    client.post(
        f"{base}/characters/{mira}/memories",
        json={
            "title": "Flood",
            "content": "x",
            "category": "childhood",
            "location_entity_id": place,
        },
    )
    joss = make_character(client, base, "Joss")["entity"]["id"]
    ai.reply = {"transcript": [{"speaker_id": joss, "line": "Goodbye"}]}
    for scenario in ("Parting", "Earlier"):
        client.post(
            f"{base}/interactions",
            json={
                "participant_ids": [mira, joss],
                "scenario": scenario,
                "knowledge": {joss: "It ends"},
            },
        )
    for gone in (place, joss):
        assert client.delete(f"{base}/entities/{gone}").status_code in (200, 204)

    doc = client.get(f"{base}/export").json()
    target = f"/api/v1/workspaces/{tenant.workspace_id}/universes/import"
    imported = client.post(target, json=doc)
    assert imported.status_code == 201, imported.text
    copy = f"/api/v1/universes/{imported.json()['universe_id']}"
    scene, other = client.get(f"{copy}/interactions").json()
    assert scene["participants"] == other["participants"]
    assert scene["transcript"][0]["line"] == "Goodbye"
    assert scene["transcript"][0]["speaker_id"] == scene["participants"][1]
    assert scene["participants"][1] != joss


def test_scene_location_reaches_the_prompt_in_a_large_universe(
    client: TestClient, world: tuple[Tenant, str], ai: Scripted
) -> None:
    _, base = world
    cast = [make_character(client, base, n)["entity"]["id"] for n in ("Mira", "Joss")]
    for n in range(42):
        make_entity(client, base, "world", f"Aaa {n:02}")
    place = make_entity(client, base, "world", "Zenith")
    ai.reply = {"transcript": [{"speaker_id": cast[0], "line": "Here"}]}
    body = {
        "participant_ids": cast,
        "scenario": "They meet",
        "location_entity_id": place,
    }
    assert client.post(f"{base}/interactions", json=body).status_code == 201
    assert "Location: Zenith" in ai.prompt


def test_guardian_compares_every_record_of_an_ability(
    client: TestClient, world: tuple[Tenant, str]
) -> None:
    _, base = world
    url = f"{base}/characters/{make_character(client, base, 'Mira')['entity']['id']}"
    for state in ("latent", "has", "cannot"):
        res = client.post(f"{url}/abilities", json={"name": "Flight", "status": state})
        assert res.status_code == 201, res.text
    report = client.post(f"{url}/consistency-reports", json={}).json()
    assert [f["area"] for f in report["findings"]] == ["abilities"]


def test_gemini_schema_keeps_properties_named_like_keywords() -> None:
    schema = {
        "title": "Memory",
        "type": "object",
        "properties": {"title": {"type": "string", "title": "Title"}},
        "required": ["title"],
    }
    assert _sanitize_gemini_schema(schema) == {
        "type": "object",
        "properties": {"title": {"type": "string"}},
        "required": ["title"],
    }
