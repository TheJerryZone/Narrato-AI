import asyncio
import copy
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from PIL import Image, ImageDraw

from app.ai.images import ReferenceImage
from app.ai.types import AIProviderError
from app.ai.video import GeminiVideoProvider, GeneratedVideo, VideoRequest
from app.motion.compose import frame
from app.motion.jobs import generate_one, render_one
from app.motion.render import VideoReader, output_size
from app.motion.schemas import Clip, Reel
from tests.test_phase04_characters import make_character, make_universe, set_role
from tests.test_phase06_visual import upload

WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 40


@pytest.fixture
def motion(client, tenant_factory):
    tenant = tenant_factory()
    base = make_universe(client, tenant)
    hero = make_character(client, base, "Sol")["entity"]["id"]
    art = upload(client, base)
    reel = dict(
        title="Moonrise",
        technique="Motion comic",
        style_mode="manga",
        shots=[dict(title="Jetty", characters=[hero])],
        tracks=[
            dict(
                title="Art",
                kind="image",
                clips=[
                    dict(
                        title="Moon",
                        asset_id=art,
                        start=0,
                        length=2000,
                        keys=[dict(at=0), dict(at=2000, scale=1.4)],
                    )
                ],
            ),
            dict(
                title="FX",
                kind="effect",
                clips=[dict(title="Lines", effect="speed_lines", start=0, length=500)],
            ),
        ],
    )
    r = client.post(base + "/motion", json={"reel": reel})
    assert r.status_code == 201, r.text
    path = base + "/motion/" + r.json()["id"]
    return tenant, base, path, client.get(path).json()["reel"], hero


def save(client, path, reel, version=1):
    return client.post(path + "/cuts", json=dict(reel=reel, version=version))


def test_concurrent_saves_and_history(client, motion):
    _, base, path, reel, _ = motion
    edited = copy.deepcopy(reel)
    edited["tracks"][0]["clips"][0]["length"] = 3000
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(
            pool.map(lambda _: save(client, path, edited).status_code, range(2))
        )
    assert codes == [200, 409]
    assert client.get(path).json()["reel"] == edited
    assert client.get(path + "/cuts/1").json() == reel
    asset = reel["tracks"][0]["clips"][0]["asset_id"]
    assert client.delete(f"{base}/assets/{asset}").status_code == 409


def test_rejects_invalid_timeline(client, motion):
    _, base, path, reel, _ = motion

    def attempt(change):
        bad = copy.deepcopy(reel)
        change(bad)
        return save(client, path, bad).status_code

    clip = lambda r: r["tracks"][0]["clips"][0]  # noqa: E731
    assert attempt(lambda r: clip(r).update(length=1000)) == 422
    assert attempt(lambda r: clip(r).update(effect="rain")) == 422
    assert attempt(lambda r: r["tracks"][0].update(kind="music")) == 422
    assert attempt(lambda r: r["shots"].clear() or clip(r).update(asset_id=None)) == 422
    assert client.get(path).json()["project"]["version"] == 1


def test_audio_upload_and_track(client, motion):
    _, base, path, reel, _ = motion
    bad = client.post(base + "/assets", files={"file": ("a.wav", b"nope", "audio/wav")})
    assert bad.status_code == 415
    r = client.post(base + "/assets", files={"file": ("a.wav", WAV, "audio/x-wav")})
    assert r.status_code == 201, r.text
    reel["tracks"].append(
        dict(
            title="Score",
            kind="music",
            clips=[dict(title="Bed", asset_id=r.json()["id"], start=0, length=900)],
        )
    )
    assert save(client, path, reel).status_code == 200


def test_isolation_and_roles(client, motion, tenant_factory):
    outsider = tenant_factory("rival@narrato.test", "rival")
    tenant, base, path, reel, hero = motion
    other = make_universe(client, tenant, "Other")
    headers = {"X-Narrato-Dev-User": outsider.email}
    assert client.get(path, headers=headers).status_code == 404
    pid = path.rsplit("/", 1)[1]
    assert client.get(f"{other}/motion/{pid}").status_code == 404
    assert client.post(other + "/motion", json={"reel": reel}).status_code == 422
    profile = dict(character_id=hero, title="Core")
    assert client.post(other + "/motion/profiles", json=profile).status_code == 422
    r = client.post(base + "/motion/profiles", json=profile)
    assert r.status_code == 201, r.text
    assert client.get(path).json()["profiles"][0]["character_id"] == hero
    set_role(tenant, "viewer")
    assert client.get(path).status_code == 200
    assert save(client, path, reel).status_code == 403


def run(client, step):
    return client.portal.call(step, client.app)


def test_render_exports_the_saved_version(client, motion, tmp_path):
    _, _, path, reel, _ = motion
    r = client.post(path + "/renders", json=dict(version=1, height=360))
    assert r.status_code == 202, r.text
    again = client.post(path + "/renders", json=dict(version=1, height=360))
    assert again.status_code == 409
    assert run(client, render_one)
    job = client.get(path).json()["renders"][0]
    assert (job["status"], job["progress"]) == ("done", 100), job
    file = client.get(f"{path}/renders/{job['id']}/file")
    assert file.content[4:8] == b"ftyp"
    out = tmp_path / "o.mp4"
    out.write_bytes(file.content)
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries"]
        + ["stream=width,height,nb_frames", "-of", "csv=p=0", str(out)],
        text=True,
    )
    assert probe.strip() == "640,360,48"
    client.post(path + "/renders", json=dict(version=1, height=360, kind="gif"))
    assert run(client, render_one)
    job = client.get(path).json()["renders"][0]
    assert client.get(f"{path}/renders/{job['id']}/file").content[:4] == b"GIF8"


def test_failed_and_cancelled_renders_keep_the_reel(client, motion):
    _, base, path, reel, _ = motion
    bad = client.post(
        base + "/assets",
        files={"file": ("x.mp3", b"ID3" + b"\x00" * 200, "audio/mpeg")},
    ).json()["id"]
    edited = copy.deepcopy(reel)
    clip = dict(title="Broken", asset_id=bad, start=0, length=900)
    edited["tracks"].append(dict(title="Score", kind="music", clips=[clip]))
    assert save(client, path, edited).status_code == 200
    client.post(path + "/renders", json=dict(version=2, height=360))
    assert run(client, render_one)
    job = client.get(path).json()["renders"][0]
    assert job["status"] == "failed" and "media" in job["error"]
    client.post(path + "/renders", json=dict(version=1, height=360))
    key = client.get(path).json()["renders"][0]["id"]
    assert client.delete(f"{path}/renders/{key}").status_code == 204
    assert not run(client, render_one)
    assert client.get(path).json()["project"]["version"] == 2


class Video:
    name = "fixture"
    model = "clip"
    capabilities = GeminiVideoProvider.capabilities

    def __init__(self, error=None):
        self.error = error
        self.requests = []

    async def generate(self, request):
        self.requests.append(request)
        if self.error:
            raise self.error
        return GeneratedVideo(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 40, "90 tokens")


def test_video_take_needs_approval(client, motion):
    tenant, _, path, reel, _ = motion
    shot = reel["shots"][0]["id"]
    art = reel["tracks"][0]["clips"][0]["asset_id"]
    ask = dict(version=1, kind="video", shot_id=shot, prompt="Hair drifts")
    assert client.post(path + "/generations", json=ask).status_code == 503
    client.app.state.video_provider = provider = Video()
    brief = client.post(path + "/brief", json=ask).json()
    assert "black-and-white" in brief["style"] and "Sol" in brief["prompt"]
    for change in (dict(seconds=2), dict(end_id=art), dict(resolution="8k")):
        r = client.post(path + "/generations", json=ask | change)
        assert r.status_code == 422, change
    r = client.post(
        path + "/generations", json=ask | dict(start_id=art, end_id=art, seconds=10)
    )
    assert r.status_code == 202, r.text
    assert run(client, generate_one)
    assert provider.requests[0].start and provider.requests[0].end
    assert "screentone" in provider.requests[0].prompt
    take = client.get(path).json()["generations"][0]
    assert take["status"] == "pending" and take["result_id"] is None
    assert save(client, path, reel | {"shots": [], "tracks": []}).status_code == 409
    url = f"{path}/generations/{take['id']}/review"
    set_role(tenant, "writer")
    assert client.post(url, json={"approve": True}).status_code == 403
    set_role(tenant, "owner")
    assert client.post(url, json={"approve": True}).status_code == 204
    done = client.get(path).json()
    assert done["generations"][0]["result_id"] and done["reel"] == reel


def test_provider_refusal_is_reported(client, motion):
    _, _, path, _, _ = motion
    client.app.state.video_provider = Video(
        AIProviderError("ai_quota_exceeded", "No video quota")
    )
    ask = dict(version=1, kind="video", prompt="Rain")
    assert client.post(path + "/generations", json=ask).status_code == 202
    assert run(client, generate_one)
    take = client.get(path).json()["generations"][0]
    assert (take["status"], take["error"]) == ("failed", "No video quota")
    tools = client.get(path.rsplit("/", 1)[0] + "/tools").json()
    states = {t["kind"]: t for t in tools["providers"]}
    assert states["video"]["last_error"] == "No video quota"
    assert states["voice"]["configured"] is False
    assert len({t["medium"] for t in tools["styles"]}) == 7


def test_gemini_video_adapter():
    seen = []

    def reply(request):
        seen.append(request)
        base = "https://generativelanguage.googleapis.com/v1beta/files/abc"
        if request.method == "POST":
            part = dict(type="video", uri=base + ":download?alt=media")
            step = dict(type="model_output", content=[part])
            return httpx.Response(200, json=dict(steps=[step]))
        if request.url.path.endswith(":download"):
            return httpx.Response(302, headers={"location": "https://cdn.test/v"})
        if request.url.host == "cdn.test":
            return httpx.Response(200, content=b"\x00\x00\x00\x18ftypmp42")
        return httpx.Response(200, json={"state": "ACTIVE"})

    provider = GeminiVideoProvider(
        api_key="k", model="m", transport=httpx.MockTransport(reply)
    )
    frame = ReferenceImage(b"a", "image/png")
    ask = VideoRequest("Go", 5, "720p", "16:9", frame, frame, (frame,))
    assert asyncio.run(provider.generate(ask)).data[4:8] == b"ftyp"
    body = json.loads(seen[0].content)
    assert [x["type"] for x in body["input"]] == ["image"] * 3 + ["text"]
    assert body["response_format"]["duration"] == "5s"
    assert "x-goog-api-key" not in seen[-1].headers

    refuse = GeminiVideoProvider(
        api_key="k",
        model="m",
        transport=httpx.MockTransport(lambda _: httpx.Response(429)),
    )
    with pytest.raises(AIProviderError) as error:
        asyncio.run(refuse.generate(ask))
    assert error.value.code == "ai_quota_exceeded"


def test_timeline_rules_and_findings(client, motion):
    _, _, path, _, _ = motion
    r = client.post(path + "/inspect", json=dict(version=1))
    assert r.json()["findings"] == 1
    finding = client.get(path).json()["findings"][0]
    assert "no clip" in finding["evidence"] and finding["at_ms"] == 0
    choice = dict(version=1, action="dismiss", target=finding["id"])
    assert client.post(path + "/review", json=choice).status_code == 204
    assert client.get(path).json()["findings"][0]["status"] == "dismissed"


def test_cutout_moves_only_the_lifted_region():
    art = Image.new("RGBA", (400, 200), "white")
    ImageDraw.Draw(art).ellipse([280, 80, 320, 120], fill="black")
    cut = dict(x=0.65, y=0.35, w=0.2, h=0.3, feather=0.2)
    clip = dict(title="Eye", asset_id=uuid4(), start=0, length=1000, cutout=cut)
    track = dict(title="Layer", kind="character", clips=[clip])

    def draw(**key):
        clip["keys"] = [dict(at=0, **key)]
        reel = Reel(title="A", technique="B", width=400, height=240, tracks=[track])
        return frame(reel, 0, (400, 200), lambda *_: art).convert("L")

    still, moved = draw(), draw(x=-0.25)
    assert still.getpixel((300, 100)) < 20 and still.getpixel((10, 10)) < 20
    assert moved.getpixel((200, 100)) < 20 and moved.getpixel((225, 100)) > 200
    assert draw(rotation=90).getpixel((300, 125)) > 200


@pytest.mark.parametrize("fps", [12, 24, 25, 30])
def test_video_frames_play_once_in_order(tmp_path, fps):
    path = tmp_path / "v.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i"]
        + [f"testsrc=size=64x64:rate={fps}:duration=2", str(path)],
        check=True,
    )
    clip = Clip(title="V", asset_id=uuid4(), start=0, length=2000)
    reader = VideoReader(path, clip, fps, (64, 64))
    try:
        seen = []
        for i in range(fps):
            reader.at(i * 1000 // fps)
            seen.append(reader.index)
    finally:
        reader.close()
    assert seen == list(range(fps))


def test_output_uses_the_requested_height():
    reel = Reel(title="A", technique="B")
    assert output_size(reel, 1080) == (1920, 1080)
    assert output_size(reel, 360) == (640, 360)


def test_simultaneous_captions_stack():
    def lit(*lines):
        clips = [
            dict(title="L", text=x, start=i, length=1000, color="#ff0000")
            for i, x in enumerate(lines)
        ]
        tracks = [dict(title="D", kind="dialogue", clips=clips)]
        reel = Reel(title="A", technique="B", tracks=tracks)
        red = frame(reel, 500, (640, 360), lambda *_: None).getchannel("R")
        return red.point(lambda v: 255 if v > 200 else 0).getbbox()

    one, two = lit("Mist"), lit("Mist", "Mist")
    assert two[3] == one[3]
    assert two[3] - two[1] > (one[3] - one[1]) * 1.8
