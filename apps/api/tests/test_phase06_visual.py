import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from app.ai.factory import get_optional_ai_provider
from app.ai.images import GeneratedImage
from app.ai.types import AIProviderError, CompletionResult
from app.visual.frames import work_one
from tests.test_phase04_characters import make_character, make_universe, png, set_role


def upload(client, base):
    r = client.post(base + "/assets", files={"file": ("art.png", png(), "image/png")})
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.fixture
def production(client, tenant_factory):
    tenant = tenant_factory()
    base = make_universe(client, tenant)
    hero = make_character(
        client, base, "Sol", appearance={"hair": "Silver", "eyes": "Blue"}
    )["entity"]["id"]
    art = upload(client, base)
    story = client.post(
        base + "/stories",
        json={
            "items": [
                dict(kind="brief", title="Moon", settings={}),
                dict(
                    kind="scene",
                    title="Night",
                    body="At the jetty",
                    dialogue="Sol: Quiet.",
                    characters=[hero],
                    moment=20,
                ),
            ]
        },
    ).json()
    scene = client.get(base + "/stories/" + story["id"]).json()["items"][1]
    sid = str(uuid4())
    board = dict(
        title="Moon",
        direction={"style": "Gouache"},
        scenes=[dict(id=sid, title="At night", section_id=scene["id"])],
        panels=[
            dict(
                scene_id=sid,
                title="Jetty",
                cast=[dict(character_id=hero)],
                asset_id=art,
            )
        ],
    )
    r = client.post(base + "/visual", json={"board": board, "story_id": story["id"]})
    assert r.status_code == 201, r.text
    path = base + "/visual/" + r.json()["id"]
    return tenant, base, path, client.get(path).json()["board"]


def save(client, path, b, v=1):
    return client.post(path + "/cuts", json=dict(board=b, version=v))


def test_board(client, production):
    _, base, path, b = production
    frame = b["panels"][0]
    layer = dict(kind="frame", panel_id=frame["id"], x=0, y=0, w=600, h=800)
    b["pages"] = [
        dict(
            title="Strip",
            vertical=True,
            height=12000,
            layers=[layer, dict(kind="speech", text="夜", x=150, y=250, w=250, h=130)],
        )
    ]
    with ThreadPoolExecutor(2) as pool:
        assert sorted(
            pool.map(lambda _: save(client, path, b).status_code, range(2))
        ) == [200, 409]
    assert client.get(path).json()["board"]["pages"][0]["layers"][1]["text"] == "夜"
    assert client.get(path + "/cuts/1").json()["pages"] == []
    assert client.delete(base + "/assets/" + frame["asset_id"]).status_code == 409
    assert (
        client.post(
            path + "/review", json=dict(action="lock", target=frame["id"], version=2)
        ).status_code
        == 204
    )
    frame["asset_id"] = None
    assert save(client, path, b, 2).status_code == 409
    assert (
        client.post(
            path + "/review", json=dict(action="unlock", target=frame["id"], version=2)
        ).status_code
        == 204
    )
    assert save(client, path, b, 2).is_success
    assert save(client, path, client.get(path + "/cuts/1").json(), 3).is_success
    assert client.get(path).json()["board"]["panels"][0]["asset_id"]


def test_access(client, production, tenant_factory):
    tenant, base, path, b = production
    other = make_universe(client, tenant, "Other")
    assert client.get(path.replace(base, other)).status_code == 404
    assert client.post(other + "/visual", json={"board": b}).status_code == 422
    assert (
        client.post(
            other + "/visual",
            json={
                "board": {
                    "title": "x",
                    "vault": [
                        {"asset_id": b["panels"][0]["asset_id"], "category": "art"}
                    ],
                }
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            other + "/visual",
            json={
                "board": {"title": "x"},
                "story_id": client.get(path).json()["project"]["story_id"],
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            base + "/assets",
            files={"file": ("big.png", b"a" * (10 * 1024 * 1024 + 1), "image/png")},
        ).status_code
        == 413
    )
    for role in ("reviewer", "viewer"):
        set_role(tenant, role)
        assert save(client, path, b).status_code == 403
        assert (
            client.post(
                path + "/review",
                json=dict(action="lock", target=b["panels"][0]["id"], version=1),
            ).status_code
            == 403
        )
    set_role(tenant, "owner")
    assert (
        client.post(
            path + "/review", json=dict(action="archive", version=1)
        ).status_code
        == 204
    )
    assert client.get(path).status_code == 404
    assert (
        client.post(path + "/review", json=dict(action="reopen", version=1)).status_code
        == 204
    )
    import psycopg

    from tests.conftest import DATABASE_SYNC_URL

    tenant_factory(email="other@studio.local", slug="outsider")
    with psycopg.connect(DATABASE_SYNC_URL) as conn:
        conn.execute(
            "DELETE FROM organization_memberships WHERE user_id=%s", (tenant.user_id,)
        )
    assert client.get(path).status_code == 404
    assert client.get(path + "/cuts/1").status_code == 404
    assert save(client, path, b).status_code == 404


class Art:
    model = "ink"
    name = "fixture"
    editing = True
    conditioning = True
    error = None

    async def generate(self, prompt, references):
        self.prompt = prompt
        self.references = references
        if self.error:
            raise AIProviderError(self.error, "Unavailable")
        return GeneratedImage(png(), "image/png")


def test_job_and_approval(client, production):
    _, base, path, b = production
    panel = b["panels"][0]
    hero = panel["cast"][0]["character_id"]
    url = f"{base}/characters/{hero}/references"
    ref = client.post(
        url, json={"slot": "alternate", "asset_id": panel["asset_id"]}
    ).json()
    b["looks"] = [
        dict(character_id=hero, label="Younger", end=19),
        dict(character_id=hero, label="Older", start=20, references=[ref["id"]]),
    ]
    assert save(client, path, b).status_code == 422
    assert client.post(
        url + "/" + ref["id"] + "/approval",
        json={"expected_version": 1, "approved": True},
    ).is_success
    assert save(client, path, b).is_success
    art = Art()
    client.app.state.image_provider = art
    r = client.post(path + "/frames", json={"version": 2, "panel_id": panel["id"]})
    assert r.status_code == 202, r.text
    job = r.json()["id"]
    assert client.portal.call(work_one, client.app)
    assert "Older" in art.prompt and "Younger" not in art.prompt
    assert (
        "Gouache" in art.prompt
        and "Silver" in art.prompt
        and "At the jetty" in art.prompt
    )
    assert len(art.references) == 1
    assert client.get(path + "/frames/" + job).content.startswith(b"\x89PNG")
    assert len(client.get(base + "/assets").json()) == 1
    assert client.post(
        path + "/review", json=dict(action="approve", target=job, version=2)
    ).is_success
    assert len(client.get(base + "/assets").json()) == 2
    assert (
        client.get(path).json()["board"]["panels"][0]["asset_id"] == panel["asset_id"]
    )
    assert (
        client.post(
            path + "/review", json=dict(action="reject", target=job, version=2)
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "error,tries", [("ai_quota_exceeded", 1), ("ai_provider_unavailable", 2)]
)
def test_job_errors(client, production, error, tries):
    _, _, path, b = production
    payload = dict(version=1, panel_id=b["panels"][0]["id"], mode="edit")
    assert client.post(path + "/frames", json=payload).status_code == 503
    art = Art()
    art.error = error
    client.app.state.image_provider = art
    assert client.post(path + "/frames", json=payload).status_code == 202
    for _ in range(tries):
        assert client.portal.call(work_one, client.app)
    job = client.get(path).json()["jobs"][0]
    assert (
        job["status"] == "failed" and job["attempts"] == tries and not job["result_id"]
    )


class Director:
    vision = True

    async def complete(self, request):
        self.request = request
        return CompletionResult(json.dumps(self.reply), "test", "fixture")


def test_adaptation_analysis(client, production):
    _, _, path, b = production
    payload = dict(version=1, task="adapt")
    assert client.post(path + "/direct", json=payload).status_code == 503
    director = Director()
    client.app.dependency_overrides[get_optional_ai_provider] = lambda: director
    director.reply = {
        "advice": "good",
        "shots": [
            dict(
                source=2,
                cast=["Sol"],
                scene="Jetty",
                location="Port",
                shot="Splash",
                action="Look",
                distance="Wide",
                angle="Low",
                blocking="left",
                expression="quiet",
                lighting="moon",
                emotion="fear",
                dialogue="Quiet.",
                layout="Inset",
                transition="Cut",
            )
        ],
    }
    answer = client.post(path + "/direct", json=payload).json()
    assert (
        answer["panels"][0]["cast"][0]["character_id"]
        == b["panels"][0]["cast"][0]["character_id"]
    )
    assert client.get(path).json()["board"] == b
    director.reply = {"advice": "Looks different", "concerns": ["Coat changed."]}
    assert client.post(
        path + "/direct",
        json=dict(version=1, task="inspect", panel_id=b["panels"][0]["id"]),
    ).is_success
    assert director.request.images[0].startswith(b"\xff\xd8")
    issue = client.get(path).json()["findings"][0]
    assert issue["panel_id"] == b["panels"][0]["id"]
    assert client.post(
        path + "/review", json=dict(version=1, action="dismiss", target=issue["id"])
    ).is_success


def test_guardian_and_reuse(client, production):
    _, base, path, b = production
    panel = b["panels"][0]
    b["panels"].append({**panel, "id": str(uuid4()), "cast": []})
    assert save(client, path, b).is_success
    response = client.post(path + "/direct", json={"task": "guardian", "version": 2})
    assert response.is_success
    assert client.get(path).json()["findings"][0]["panel_id"] == b["panels"][1]["id"]
    art = panel["asset_id"]
    assert client.post(
        base + "/visual/styles",
        json={"title": "Matte", "direction": {"references": [art]}},
    ).is_success
    other = client.post(
        base + "/visual",
        json={"board": {"title": "Second", "direction": {"references": [art]}}},
    ).json()
    assert (
        client.get(base + "/visual/" + other["id"]).json()["profiles"][0]["title"]
        == "Matte"
    )
    assert (
        client.post(
            path + "/exports",
            json=dict(
                version=2,
                target="All pages",
                profile="Native",
                status="completed",
                size=120,
            ),
        ).status_code
        == 204
    )
    b["vault"] = [{"asset_id": art, "category": "Frame", "replaces": art}]
    assert save(client, path, b, 2).status_code == 422


def test_pending_panel_guard_and_rejection(client, production):
    _, base, path, b = production
    client.app.state.image_provider = Art()
    payload = dict(
        mode="edit",
        prompt="Deep blue background",
        version=1,
        panel_id=b["panels"][0]["id"],
    )
    job = client.post(path + "/frames", json=payload).json()
    assert save(client, path, {**b, "panels": []}).status_code == 409
    assert save(client, path, {**b, "title": "Next cut"}).is_success
    assert client.portal.call(work_one, client.app)
    assert client.get(path + "/frames/" + job["id"]).is_success
    assert client.post(
        path + "/review", json=dict(version=2, target=job["id"], action="reject")
    ).is_success
    assert client.get(path + "/frames/" + job["id"]).status_code == 404
    assert len(client.get(base + "/assets").json()) == 1
    assert save(client, path, {**b, "panels": []}, 2).is_success


def test_full_script_dialogue_fits_lettering(client, production):
    _, _, path, b = production
    line = "台" * 6000
    b["pages"] = [
        dict(
            title="Script",
            layers=[dict(kind="speech", text=line, x=0, y=0, w=500, h=420)],
        )
    ]
    assert save(client, path, b).is_success
    assert client.get(path).json()["board"]["pages"][0]["layers"][0]["text"] == line
