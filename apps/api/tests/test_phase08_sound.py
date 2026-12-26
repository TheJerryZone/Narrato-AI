import asyncio
import base64
import io
import json
import subprocess
import wave
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import update

from app.ai.speech import GeminiSpeechProvider, Speech, SpeechBusyError, Voice
from app.ai.types import AIProviderError
from app.models.sound import VoiceRecording
from app.sound.effects import EFFECTS, effect
from app.sound.extract import Cast, extract
from app.sound.jobs import speak_one
from tests.test_phase04_characters import make_character, make_universe, set_role


def tone(ms=1000):
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(b"\x00\x20\x00\xe0" * (12 * ms))
    return out.getvalue()


class FakeSpeech:
    name = "gemini"
    model = "test-tts"

    def __init__(self):
        self.calls = []
        self.fail = None

    async def voices(self, language, gender, search):
        return [Voice("Kore", "Kore", "en-US", "", "female", "", "Firm")]

    async def speak(self, text, voice, style):
        self.calls.append((text, voice, style))
        if self.fail:
            raise self.fail
        return Speech(tone(), 1000, "42 tokens")


@pytest.fixture
def speech(client):
    client.app.state.speech_provider = FakeSpeech()
    return client.app.state.speech_provider


def work(client):
    return client.portal.call(speak_one, client.app)


@pytest.fixture
def sound(client, tenant_factory, speech):
    tenant = tenant_factory()
    base = make_universe(client, tenant)
    mira = make_character(client, base, "Mira")["entity"]["id"]
    sol = make_character(client, base, "Sol")["entity"]["id"]
    chapter, scene, other = (str(uuid4()) for _ in range(3))
    story = client.post(
        base + "/stories",
        json={
            "items": [
                dict(kind="brief", title="Moon", settings={}),
                dict(kind="chapter", title="One", id=chapter),
                dict(
                    kind="scene",
                    title="Jetty",
                    id=scene,
                    parent_id=chapter,
                    characters=[mira, sol],
                    body="The lamp guttered.",
                    dialogue="Mira: You came back?\nSol (quietly): I said I would.",
                ),
                dict(
                    kind="scene",
                    title="Later",
                    id=other,
                    parent_id=chapter,
                    dialogue="Mira: Goodbye.",
                ),
            ]
        },
    )
    assert story.status_code == 201, story.text
    r = client.post(
        base + "/sound",
        json=dict(title="Jetty audio", story_id=story.json()["id"], section_id=scene),
    )
    assert r.status_code == 201, r.text
    for who in (mira, sol, None):
        saved = client.put(
            base + "/sound/profiles",
            json=dict(character_id=who, voice="Kore", voice_name="Kore", pace="slow"),
        )
        assert saved.status_code == 200, saved.text
    return dict(
        tenant=tenant,
        base=base,
        path=base + "/sound/" + r.json()["id"],
        mira=mira,
        sol=sol,
        scene=scene,
        other=other,
        chapter=chapter,
    )


def studio(client, s):
    r = client.get(s["path"])
    assert r.status_code == 200, r.text
    return r.json()


def record(client, s, line):
    r = client.post(s["path"] + "/speak", json={"lines": [line]})
    assert r.status_code == 202, r.text
    assert work(client)
    return r.json()[0]["id"]


def review(client, s, key, approve=True):
    return client.post(
        f"{s['path']}/recordings/{key}/review", json={"approve": approve}
    )


def mix_of(asset, kind="dialogue", **clip):
    return {
        "tracks": [
            dict(
                title=kind,
                kind=kind,
                clips=[dict(title="A", asset_id=asset, start=0, length=1000) | clip],
            )
        ]
    }


def test_import_edit_and_order(client, sound):
    lines = studio(client, sound)["lines"]
    assert [(x["speaker"], x["character_id"], x["delivery"]) for x in lines] == [
        ("Narrator", None, ""),
        ("Mira", sound["mira"], ""),
        ("Sol", sound["sol"], "quietly"),
    ]
    again = client.post(sound["path"] + "/import", json={"section_id": sound["scene"]})
    assert again.json() == 0
    added = client.post(
        sound["path"] + "/import", json={"section_id": sound["chapter"]}
    )
    assert added.json() == 1
    line = lines[1]
    url = f"{sound['path']}/lines/{line['id']}"
    body = dict(speaker="Mira", character_id=sound["mira"], text="Really?", revision=1)
    assert client.put(url, json=body).status_code == 200
    assert client.put(url, json=body).status_code == 409
    ids = [x["id"] for x in studio(client, sound)["lines"]][::-1]
    assert client.post(sound["path"] + "/order", json={"lines": ids}).status_code == 204
    assert [x["id"] for x in studio(client, sound)["lines"]] == ids
    bad = client.post(sound["path"] + "/order", json={"lines": ids[:2]})
    assert bad.status_code == 409


def test_narration_can_be_added_after_matching_dialogue(client, sound):
    base, scene = sound["base"], str(uuid4())
    items = [
        dict(kind="brief", title="Echo", settings={}),
        dict(
            kind="scene", title="E", id=scene, body="Silence.", dialogue="Sol: Silence."
        ),
    ]
    story = client.post(base + "/stories", json={"items": items}).json()["id"]
    body = dict(title="E", story_id=story, section_id=scene, narration=False)
    s = {"path": f"{base}/sound/{client.post(base + '/sound', json=body).json()['id']}"}
    assert client.post(s["path"] + "/import", json={"section_id": scene}).json() == 1
    lines = studio(client, s)["lines"]
    assert [x["speaker"] for x in lines] == ["Sol", "Narrator"]
    voiced = dict(
        speaker="Mira", character_id=sound["mira"], text="Silence.", revision=1
    )
    url = f"{s['path']}/lines/{lines[1]['id']}"
    assert client.put(url, json=voiced).status_code == 200
    assert client.post(s["path"] + "/import", json={"section_id": scene}).json() == 0


def test_profiles_are_one_per_speaker(client, sound):
    r = client.put(
        sound["base"] + "/sound/profiles",
        json=dict(character_id=None, voice="Puck", voice_name="Puck"),
    )
    assert r.status_code == 200
    profiles = studio(client, sound)["profiles"]
    assert len(profiles) == 3
    assert [p["voice"] for p in profiles if not p["character_id"]] == ["Puck"]
    stray = client.put(
        sound["base"] + "/sound/profiles",
        json=dict(character_id=str(uuid4()), voice="Puck", voice_name="Puck"),
    )
    assert stray.status_code in (404, 422)


def test_regenerating_one_line_keeps_approved_audio(client, sound, speech):
    _, first, second = studio(client, sound)["lines"]
    take = record(client, sound, first["id"])
    assert speech.calls[-1] == ("You came back?", "Kore", "speaking slowly")
    job = studio(client, sound)["lines"][1]["recordings"][0]
    assert (job["status"], job["duration_ms"], job["usage"]) == (
        "pending",
        1000,
        "42 tokens",
    )
    heard = client.get(f"{sound['base']}/sound/recordings/{take}/audio")
    assert heard.content == tone()
    assert review(client, sound, take).status_code == 204
    record(client, sound, second["id"])
    assert speech.calls[-1][2] == "quietly, speaking slowly"
    newer = record(client, sound, first["id"])
    line = studio(client, sound)["lines"][1]
    assert line["recording_id"] == take
    assert [x["id"] for x in line["recordings"]] == [newer, take]
    assert review(client, sound, newer).status_code == 204
    assert studio(client, sound)["lines"][1]["recording_id"] == newer
    assert review(client, sound, take).status_code == 204
    line = studio(client, sound)["lines"][1]
    assert line["recording_id"] == take
    asset = next(x for x in line["recordings"] if x["id"] == take)["asset_id"]
    assert client.delete(f"{sound['path']}/lines/{first['id']}").status_code == 204
    kept = client.get(f"{sound['base']}/assets/{asset}/content")
    assert kept.content == tone()


def test_rejected_take_is_not_kept(client, sound):
    line = studio(client, sound)["lines"][1]
    take = record(client, sound, line["id"])
    assert review(client, sound, take, False).status_code == 204
    assert review(client, sound, take).status_code == 409
    url = f"{sound['base']}/sound/recordings/{take}/audio"
    assert client.get(url).status_code == 404
    assert studio(client, sound)["lines"][1]["recording_id"] is None


def test_rate_limits_wait_and_quota_failures_do_not(client, sound, speech):
    lines = studio(client, sound)["lines"]
    speech.fail = SpeechBusyError("Busy", 47)
    ids = [lines[1]["id"], lines[2]["id"]]
    client.post(sound["path"] + "/speak", json={"lines": ids})
    assert client.post(sound["path"] + "/speak", json={"lines": ids}).json() == []
    assert work(client)
    job = studio(client, sound)["lines"][1]["recordings"][0]
    assert job["status"] == "queued" and "again" in job["error"]
    # The second line waits too, so nothing else is due.
    assert not work(client)

    async def due(app):
        async with app.state.session_factory() as db:
            await db.execute(
                update(VoiceRecording)
                .where(VoiceRecording.line_id.in_([UUID(x) for x in ids]))
                .values(run_after=datetime.now(UTC) - timedelta(seconds=1))
            )
            await db.commit()

    client.portal.call(due, client.app)
    speech.fail = AIProviderError("ai_quota_exceeded", "Out of voice quota")
    assert work(client)
    job = studio(client, sound)["lines"][1]["recordings"][0]
    assert (job["status"], job["error"]) == ("failed", "Out of voice quota")
    assert studio(client, sound)["speech"]["last_error"] == "Out of voice quota"
    speech.fail = None
    assert work(client)
    data = studio(client, sound)
    assert data["lines"][2]["recordings"][0]["status"] == "pending"
    assert data["speech"]["last_error"] is None


def test_preview_and_missing_setup(client, sound):
    r = client.post(
        sound["base"] + "/sound/profiles/preview",
        json=dict(character_id=sound["mira"], text="Hello."),
    )
    assert r.status_code == 202, r.text
    assert work(client)
    preview = studio(client, sound)["previews"][0]
    assert preview["status"] == "ready"
    url = f"{sound['base']}/sound/recordings/{preview['id']}/audio"
    assert client.get(url).status_code == 200
    client.app.state.speech_provider = None
    line = studio(client, sound)["lines"][1]["id"]
    off = client.post(sound["path"] + "/speak", json={"lines": [line]})
    assert off.status_code == 503 and "GEMINI_API_KEY" in off.text
    assert studio(client, sound)["speech"]["configured"] is False


def test_voice_and_speaker_are_required(client, sound):
    r = client.post(sound["path"] + "/lines", json=dict(speaker="Guard", text="Halt!"))
    speak = client.post(sound["path"] + "/speak", json={"lines": [r.json()]})
    assert speak.status_code == 422 and "who says" in speak.text


def test_effects_timeline_and_export(client, sound, tmp_path):
    base, path = sound["base"], sound["path"]
    one = client.post(base + "/sound/effects/rain").json()["asset_id"]
    assert client.post(base + "/sound/effects/rain").json()["asset_id"] == one
    held = {e["key"]: e["asset_id"] for e in client.get(base + "/sound/effects").json()}
    assert held["rain"] == one and held["wind"] is None and set(held) == set(EFFECTS)
    assert client.get(path + "/export").status_code == 422
    mix = mix_of(one, "sound", start=500, length=2500, volume=0.5)
    assert client.post(path + "/cuts", json=dict(version=1, mix=mix)).status_code == 200
    stale = client.post(path + "/cuts", json=dict(version=1, mix=mix))
    assert stale.status_code == 409
    clip = studio(client, sound)["mix"]["tracks"][0]["clips"][0]
    assert (clip["start"], clip["length"], clip["volume"]) == (500, 2500, 0.5)
    for kind in ("mp3", "wav"):
        r = client.get(path + "/export", params={"kind": kind})
        assert r.status_code == 200, r.text
        out = tmp_path / f"o.{kind}"
        out.write_bytes(r.content)
        length = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration"]
            + ["-of", "csv=p=0", str(out)],
            text=True,
        )
        assert float(length) == pytest.approx(3, abs=0.08)
    assert client.delete(f"{base}/assets/{one}").status_code == 409
    empty = client.post(path + "/cuts", json=dict(version=2, mix={"tracks": []}))
    assert empty.status_code == 200
    assert client.delete(f"{base}/assets/{one}").status_code in (200, 204)


def test_only_audio_belongs_on_the_timeline(client, sound):
    from tests.test_phase06_visual import upload

    art = upload(client, sound["base"])
    r = client.post(sound["path"] + "/cuts", json=dict(version=1, mix=mix_of(art)))
    assert r.status_code == 422


def test_attach_replaces_only_its_own_tracks(client, sound):
    base, path = sound["base"], sound["path"]
    line = studio(client, sound)["lines"][1]
    take = record(client, sound, line["id"])
    review(client, sound, take)
    asset = studio(client, sound)["lines"][1]["recordings"][0]["asset_id"]
    mix = mix_of(asset, character_id=sound["mira"], text="You came back?")
    assert client.post(path + "/cuts", json=dict(version=1, mix=mix)).status_code == 200
    shots = [dict(title="A", duration=2000), dict(title="B", duration=3000)]
    reel = dict(title="Moon", technique="Anime", shots=shots)
    reel["tracks"] = [dict(title="Keep", kind="music", clips=[])]
    made = client.post(base + "/motion", json={"reel": reel}).json()
    url = base + "/motion/" + made["id"]
    shot = client.get(url).json()["reel"]["shots"][1]["id"]

    def attach(cut, **extra):
        return client.post(
            path + "/attach",
            json=dict(version=2, animation_id=made["id"], animation_version=cut)
            | extra,
        )

    r = attach(1, shot_id=shot, captions=True)
    assert r.status_code == 200, r.text
    assert attach(1).status_code == 409
    tracks = client.get(url).json()["reel"]["tracks"]
    assert [t["title"] for t in tracks] == ["Keep", "Jetty audio · dialogue"]
    clip = tracks[1]["clips"][0]
    assert (clip["start"], clip["character_id"], clip["text"], clip["shot_id"]) == (
        2000,
        sound["mira"],
        "You came back?",
        shot,
    )
    assert attach(2).status_code == 200
    tracks = client.get(url).json()["reel"]["tracks"]
    assert len(tracks) == 2 and tracks[1]["clips"][0]["start"] == 0
    assert tracks[1]["clips"][0]["text"] == ""
    other = client.post(base + "/motion", json={"reel": reel}).json()["id"]
    assert attach(1, animation_id=other).status_code == 200
    assert attach(3).status_code == 200
    assert len(client.get(url).json()["reel"]["tracks"]) == 2
    assert attach(2, animation_id=other).status_code == 200
    swapped = client.post(path + "/cuts", json=dict(version=2, mix=mix_of(asset)))
    assert swapped.status_code == 200
    assert attach(4, version=3).status_code == 200
    assert len(client.get(url).json()["reel"]["tracks"]) == 2


def test_isolation_and_roles(client, sound, tenant_factory):
    line = studio(client, sound)["lines"][1]
    take = record(client, sound, line["id"])
    set_role(sound["tenant"], "writer")
    assert review(client, sound, take).status_code == 403
    set_role(sound["tenant"], "viewer")
    speak = client.post(sound["path"] + "/speak", json={"lines": [line["id"]]})
    assert speak.status_code == 403
    outsider = tenant_factory("rival@narrato.test", "rival")
    heard = f"/sound/recordings/{take}/audio"
    headers = {"X-Narrato-Dev-User": outsider.email}
    assert client.get(sound["path"], headers=headers).status_code == 404
    assert client.get(sound["base"] + heard, headers=headers).status_code == 404
    set_role(sound["tenant"], "owner")
    other = make_universe(client, sound["tenant"], "Other")
    key = sound["path"].rsplit("/", 1)[1]
    assert client.get(f"{other}/sound/{key}").status_code == 404
    assert client.get(other + heard).status_code == 404


def test_extraction_leaves_unknown_speakers_open():
    mira = uuid4()
    cast = Cast({mira: "Mira Vale"})
    found = extract("Guard: Halt!\nMira: No.\nAt 10:30 they left.", cast)
    assert [(x.speaker, x.character_id, x.narrator) for x in found] == [
        ("Guard", None, False),
        ("Mira Vale", mira, False),
        ("Narrator", None, True),
    ]


def test_prose_follows_the_attribution():
    mira, sol, rhea = uuid4(), uuid4(), uuid4()
    cast = Cast({mira: "Mira", sol: "Sol"})
    wide = Cast({mira: "Mira", sol: "Sol", rhea: "Rhea"})

    def who(text):
        return [x.character_id for x in extract(text, cast, wide) if not x.narrator]

    assert who("Mira said, “Come back.” Sol turned away.") == [mira]
    assert who("When Sol left, Mira said to him, “Wait.”") == [mira]
    assert who("“I will,” said Sol. “Mira, look at me.”") == [sol, sol]
    assert who("“Stop,” Rhea said. Sol turned.") == [rhea]
    assert who("“Wait,” Dr. Rhea said.") == [rhea]
    assert who("“Wait,” Mira, staring at Sol, said.") == [mira]
    assert who("“Wait.” It came from Room B. Sol turned.") == [None]
    assert who("“Mira, stop!” The lamp fell.") == [None]


def test_import_keeps_repeats_and_appends_after_gaps(client, sound):
    base, scene = sound["base"], str(uuid4())
    items = [
        dict(kind="brief", title="Echo", settings={}),
        dict(kind="scene", title="Echo", id=scene, dialogue="Mira: No.\nSol: No."),
    ]
    story = client.post(base + "/stories", json={"items": items}).json()["id"]
    made = client.post(
        base + "/sound", json=dict(title="Echo", story_id=story, section_id=scene)
    )
    s = {"path": f"{base}/sound/{made.json()['id']}"}
    lines = studio(client, s)["lines"]
    assert [x["speaker"] for x in lines] == ["Mira", "Sol"]
    again = client.post(s["path"] + "/import", json={"section_id": scene})
    assert again.json() == 0
    client.delete(f"{s['path']}/lines/{lines[0]['id']}")
    added = client.post(s["path"] + "/lines", json=dict(narrator=True, text="End."))
    assert [x["id"] for x in studio(client, s)["lines"]] == [
        lines[1]["id"],
        added.json(),
    ]


@pytest.mark.parametrize("key", EFFECTS)
def test_every_effect_is_audible(key):
    with wave.open(io.BytesIO(effect(key))) as f:
        data = f.readframes(f.getnframes())
    assert (
        max(
            abs(int.from_bytes(data[i : i + 2], "little", signed=True))
            for i in range(0, len(data), 2)
        )
        > 1000
    )


def test_gemini_request_and_refusals():
    seen = []

    def reply(request):
        seen.append(request)
        audio = {"type": "audio", "data": base64.b64encode(tone()).decode()}
        return httpx.Response(
            200,
            json={
                "steps": [{"type": "model_output", "content": [audio]}],
                "usage": {"total_tokens": 9},
            },
        )

    def provider(handler):
        return GeminiSpeechProvider(
            api_key="k", model="m", transport=httpx.MockTransport(handler)
        )

    got = asyncio.run(provider(reply).speak("Hi", "Kore", "calm"))
    assert (got.duration_ms, got.usage) == (1000, "9 tokens")
    body = json.loads(seen[0].content)
    assert body["generation_config"] == {"speech_config": [{"voice": "Kore"}]}
    note = body["input"][0]["content"][0]["annotations"][0]
    assert note == {"type": "speech_metadata", "style": "calm"}
    for headers, kind in (
        ({"retry-after": "47"}, SpeechBusyError),
        ({}, AIProviderError),
    ):
        refuse = provider(lambda _, h=headers: httpx.Response(429, headers=h))
        with pytest.raises(AIProviderError) as caught:
            asyncio.run(refuse.speak("Hi", "Kore", ""))
        assert type(caught.value) is kind
    empty = provider(lambda _: httpx.Response(200, json={"steps": []}))
    with pytest.raises(AIProviderError):
        asyncio.run(empty.speak("Hi", "Kore", ""))
