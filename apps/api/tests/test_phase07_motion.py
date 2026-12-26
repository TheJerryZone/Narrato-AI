import copy
from concurrent.futures import ThreadPoolExecutor

import pytest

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
