"""Phase 03 AI worldbuilding, suggestion approval, context builder, and Universe Intelligence tests."""

import json
from collections.abc import Callable
from uuid import uuid4

from fastapi.testclient import TestClient

from app.ai.factory import get_ai_provider
from app.ai.types import AIProviderError, CompletionRequest, CompletionResult
from tests.conftest import Tenant


class FakeProvider:
    def __init__(self, payload: dict | Exception) -> None:
        self._payload = payload

    @property
    def name(self) -> str:
        return "fake"

    @property
    def default_model(self) -> str:
        return "fake-1"

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        if isinstance(self._payload, Exception):
            raise self._payload
        return CompletionResult(
            content=json.dumps(self._payload),
            provider="fake",
            model="fake-1",
            input_tokens=120,
            output_tokens=240,
        )


def _create_universe(client: TestClient, workspace_id: str) -> str:
    res = client.post(
        f"/api/v1/workspaces/{workspace_id}/universes",
        json={
            "name": "Mythos",
            "genre": "science_fiction",
            "universe_type": "original",
            "primary_language": "en",
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_ai_unavailable_by_default(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _create_universe(client, tenant.workspace_id)

    status = client.get("/api/v1/ai/status")
    assert status.status_code == 200
    assert status.json()["available"] is False

    res = client.post(
        f"/api/v1/universes/{uid}/ai/generations",
        json={"kind": "world"},
    )
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "ai_unavailable"


def test_generation_validation_dependency_and_batch_approve(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _create_universe(client, tenant.workspace_id)

    fake = FakeProvider(
        {
            "entities": [
                {
                    "temp_key": "w1",
                    "entity_type": "world",
                    "name": "Vespera",
                    "summary": "A tidally locked glass world",
                    "attributes": {"world_kind": "planet"},
                    "rationale": "Core setting",
                },
                {
                    "temp_key": "c1",
                    "entity_type": "continent",
                    "name": "Twilight Belt",
                    "parent_temp_key": "w1",
                    "rationale": "Habitable band",
                },
                {
                    "temp_key": "bad1",
                    "entity_type": "not_a_real_type",
                    "name": "Ignored",
                },
            ],
            "relationships": [],
        }
    )
    client.app.dependency_overrides[get_ai_provider] = lambda: fake
    try:
        gen = client.post(
            f"/api/v1/universes/{uid}/ai/generations",
            json={"kind": "world", "instruction": "Build a glass world"},
        )
        assert gen.status_code == 201, gen.text
        data = gen.json()
        assert len(data["suggestions"]) == 2
        assert len(data["generation"]["validation_issues"]) == 1

        # Nothing written to entities yet
        assert client.get(f"/api/v1/universes/{uid}/entities").json()["total"] == 0

        world_sug, cont_sug = data["suggestions"]

        # Approving child before parent -> 409 dependency_pending
        dep = client.post(
            f"/api/v1/universes/{uid}/ai/suggestions/{cont_sug['id']}/approve",
            json={},
        )
        assert dep.status_code == 409
        assert dep.json()["error"]["code"] == "dependency_pending"

        # Batch approve handles dependency order automatically
        batch = client.post(
            f"/api/v1/universes/{uid}/ai/suggestions/approve-batch",
            json={
                "suggestion_ids": [cont_sug["id"], world_sug["id"]],
                "canon_status": "canon",
            },
        )
        assert batch.status_code == 200, batch.text
        assert len(batch.json()["applied"]) == 2

        entities = client.get(f"/api/v1/universes/{uid}/entities").json()["items"]
        assert len(entities) == 2
        assert all(e["origin"] == "ai" for e in entities)
        assert all(e["canon_status"] == "canon" for e in entities)
    finally:
        client.app.dependency_overrides.clear()


def test_ask_filters_unknown_references_and_provider_error_records_failure(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _create_universe(client, tenant.workspace_id)
    civ_id = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "civilization", "name": "Glasswrights"},
    ).json()["id"]
    fake_id = str(uuid4())

    fake = FakeProvider(
        {
            "answer": f"The [E:{civ_id}] control the kilns, unlike [E:{fake_id}].",
            "suggestions": [],
        }
    )
    client.app.dependency_overrides[get_ai_provider] = lambda: fake
    try:
        res = client.post(
            f"/api/v1/universes/{uid}/intelligence/ask",
            json={"question": "Who controls the kilns?"},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert len(body["references"]) == 1
        assert body["references"][0]["entity_id"] == civ_id
    finally:
        client.app.dependency_overrides.clear()

    failing = FakeProvider(AIProviderError("ai_provider_unavailable", "Down"))
    client.app.dependency_overrides[get_ai_provider] = lambda: failing
    try:
        fail_res = client.post(
            f"/api/v1/universes/{uid}/ai/generations",
            json={"kind": "rules"},
        )
        assert fail_res.status_code == 502
        gens = client.get(f"/api/v1/universes/{uid}/ai/generations").json()
        assert any(g["status"] == "failed" for g in gens)
    finally:
        client.app.dependency_overrides.clear()


def test_batch_approve_rolls_back_atomically_on_stale_update(
    client: TestClient, tenant_factory: Callable[..., Tenant]
) -> None:
    tenant = tenant_factory()
    uid = _create_universe(client, tenant.workspace_id)
    world_id = client.post(
        f"/api/v1/universes/{uid}/entities",
        json={"entity_type": "world", "name": "Existing World"},
    ).json()["id"]

    fake = FakeProvider(
        {
            "entities": [
                {
                    "temp_key": "new_civ",
                    "entity_type": "civilization",
                    "name": "Should Roll Back",
                }
            ],
            "updates": [
                {
                    "entity_id": world_id,
                    "summary": "AI updated summary",
                }
            ],
            "relationships": [],
        }
    )
    client.app.dependency_overrides[get_ai_provider] = lambda: fake
    try:
        gen = client.post(
            f"/api/v1/universes/{uid}/ai/generations",
            json={"kind": "consistency"},
        )
        assert gen.status_code == 201
        sugs = gen.json()["suggestions"]
        assert len(sugs) == 2

        # Bump Existing World version so the update suggestion is now stale
        upd = client.patch(
            f"/api/v1/universes/{uid}/entities/{world_id}",
            json={"expected_version": 1, "summary": "Manual edit"},
        )
        assert upd.status_code == 200

        batch = client.post(
            f"/api/v1/universes/{uid}/ai/suggestions/approve-batch",
            json={"suggestion_ids": [s["id"] for s in sugs], "canon_status": "canon"},
        )
        assert batch.status_code == 409

        # Earlier valid suggestion must NOT have been committed
        names = [
            e["name"]
            for e in client.get(f"/api/v1/universes/{uid}/entities").json()["items"]
        ]
        assert "Should Roll Back" not in names

        # Stale suggestion is marked superseded so pending queue only keeps valid proposals
        pending = client.get(
            f"/api/v1/universes/{uid}/ai/suggestions?status=pending"
        ).json()
        assert len(pending) == 1
        assert pending[0]["payload"]["name"] == "Should Roll Back"
    finally:
        client.app.dependency_overrides.clear()
