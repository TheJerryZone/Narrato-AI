import io
import zipfile
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
import pytest
from PIL import Image

from app.motion.jobs import render_one
from tests.conftest import DATABASE_SYNC_URL
from tests.test_phase04_characters import make_universe, set_role
from tests.test_phase07_motion import motion  # noqa: F401

READING = "/api/v1/reading"
NOBODY = {"X-Narrato-Dev-User": "nobody", "X-Narrato-Reader": "device-one"}


def ok(r, code=200):
    assert r.status_code == code, r.text
    return r.json() if r.content else None


def reader(email, verified=True):
    with psycopg.connect(DATABASE_SYNC_URL) as db:
        db.execute(
            "INSERT INTO users (email, display_name, is_active, email_verified_at) "
            "VALUES (%s, %s, true, %s)",
            (
                email,
                email.split("@")[0].title(),
                datetime.now(UTC) if verified else None,
            ),
        )
    return {"X-Narrato-Dev-User": email, "X-Narrato-Reader": email}


def soon(**ago):
    return (datetime.now(UTC) + timedelta(**ago)).isoformat()


def art(size=(60, 90)):
    out = io.BytesIO()
    Image.new("RGB", size, "teal").save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def desk(client, tenant_factory):
    tenant = tenant_factory()
    base = make_universe(client, tenant)
    studio = f"/api/v1/organizations/{tenant.organization_id}/publishing"
    ok(
        client.put(studio + "/profile", json=dict(handle="moon-press", name="Moon")),
        204,
    )
    return dict(tenant=tenant, base=base, home=base + "/publications", studio=studio)


def make_story(client, desk, body="The lamp guttered.\n\nShe waited."):
    one, two, scene = (str(uuid4()) for _ in range(3))
    story = ok(
        client.post(
            desk["base"] + "/stories",
            json={
                "items": [
                    dict(kind="brief", title="Moon", settings={}),
                    dict(kind="chapter", title="One & <Only>", id=one, body=body),
                    dict(
                        kind="scene",
                        title="Jetty",
                        id=scene,
                        parent_id=one,
                        body="Rain.",
                    ),
                    dict(kind="chapter", title="Two", id=two, body="Morning."),
                ]
            },
        ),
        201,
    )
    return story["id"], one, two


def make(client, desk, **extra):
    card = ok(
        client.post(desk["home"], json=dict(title="Moon Tide", author="Ada", **extra)),
        201,
    )
    return card, f"{desk['home']}/{card['id']}"


def release(client, path, **extra):
    version = ok(client.get(path))["card"]["version"]
    return client.post(
        path + "/release", json=dict(version=version, action="publish") | extra
    )


def go(client, path, chapter, **extra):
    c = next(c for c in ok(client.get(path))["chapters"] if c["id"] == chapter)
    ask = dict(action="publish", version_id=c["versions"][0]["id"]) | extra
    return client.post(f"{path}/chapters/{chapter}/release", json=ask)


@pytest.fixture
def book(client, desk):
    story, one, two = make_story(client, desk)
    card, path = make(client, desk, genre="Fantasy", tags=["Sea", "sea "])
    made = ok(
        client.post(
            path + "/chapters/from-story",
            json=dict(story_id=story, sections=[one, two]),
        ),
        201,
    )
    for key in made:
        ok(go(client, path, key), 204)
    ok(release(client, path), 204)
    return desk | dict(
        story=story, one=one, path=path, chapters=made, id=card["id"],
        slug=card["slug"], url=f"{READING}/works/{card['slug']}",
    )  # fmt: skip


def test_released_story_is_frozen_and_open_to_anyone(client, book):
    page = ok(client.get(book["url"], headers=NOBODY))
    assert [c["title"] for c in page["chapters"]] == ["One & <Only>", "Two"]
    assert page["work"]["tags"] == ["sea"] and not page["team"]
    url = f"{book['url']}/chapters/{book['chapters'][0]}"
    text = ok(client.get(url, headers=NOBODY))
    assert [b["text"] for b in text["blocks"]] == [
        "The lamp guttered.", "She waited.", "", "Rain.",
    ]  # fmt: skip
    # A new version replaces the live one only with confirmation.
    ask = dict(
        story_id=book["story"], sections=[book["one"]], chapter_id=book["chapters"][0]
    )
    ok(client.post(book["path"] + "/chapters/from-story", json=ask), 201)
    refused = go(client, book["path"], book["chapters"][0])
    assert refused.json()["error"]["code"] == "confirm_replace"
    assert ok(client.get(url, headers=NOBODY))["version_id"] == text["version_id"]
    newest = ok(client.get(book["path"]))["chapters"][0]["versions"][0]["id"]
    assert client.get(f"{url}?version={newest}", headers=NOBODY).status_code == 404
    assert ok(client.get(f"{url}?version={newest}"))["version_id"] == newest
    ok(go(client, book["path"], book["chapters"][0], replace=True), 204)
    assert ok(client.get(url, headers=NOBODY))["version_id"] == newest


def test_order_and_live_edits(client, book):
    ids = book["chapters"][::-1]
    ok(client.put(book["path"] + "/chapters/order", json=dict(chapters=ids)), 204)
    assert [c["id"] for c in ok(client.get(book["url"]))["chapters"]] == ids
    short = client.put(book["path"] + "/chapters/order", json=dict(chapters=ids[:1]))
    assert short.status_code == 409
    v = ok(client.get(book["path"]))["card"]["version"]
    edit = dict(title="Moon", author="Ada", version=v)
    assert client.put(book["path"], json=edit).json()["error"]["code"] == (
        "confirm_live_change"
    )
    ok(client.put(book["path"], json=edit | {"confirm": True}), 204)
    assert client.put(book["path"], json=edit | {"confirm": True}).status_code == 409
    assert client.delete(f"{book['path']}/chapters/{ids[0]}").status_code == 409


def test_visibility_schedule_and_block(client, book, desk):
    fan = reader("fan@example.com")
    unproven = reader("maybe@example.com", verified=False)
    find = lambda who: ok(client.get(READING + "/search", headers=who))  # noqa: E731
    see = lambda who: client.get(book["url"], headers=who).status_code  # noqa: E731
    assert len(find(NOBODY)) == 1
    ok(release(client, book["path"], visibility="unlisted"), 204)
    assert (len(find(NOBODY)), see(NOBODY)) == (0, 200)
    ok(release(client, book["path"], visibility="private"), 204)
    assert (see(NOBODY), see(fan), see({})) == (404, 404, 200)
    ok(release(client, book["path"], visibility="invite"), 204)
    for email in ("Fan@example.com", "maybe@example.com"):
        ok(client.post(book["path"] + "/invites", json=dict(email=email)), 201)
    assert (see(NOBODY), see(fan), see(unproven)) == (404, 200, 404)
    ok(release(client, book["path"], release_at=soon(days=1)), 204)
    assert (see(NOBODY), len(find(NOBODY)), see({})) == (404, 0, 200)
    ok(release(client, book["path"], release_at=soon(seconds=-1)), 204)
    assert see(NOBODY) == 200
    ok(go(client, book["path"], book["chapters"][1], release_at=soon(days=2)), 204)
    assert len(ok(client.get(book["url"], headers=NOBODY))["chapters"]) == 1
    with psycopg.connect(DATABASE_SYNC_URL) as db:
        db.execute("UPDATE publications SET blocked_at = now()")
    assert (see(NOBODY), see({}), len(find(NOBODY))) == (404, 404, 0)
    assert ok(client.get(desk["studio"]))["publications"][0]["blocked"]
    with psycopg.connect(DATABASE_SYNC_URL) as db:
        db.execute("UPDATE publications SET blocked_at = NULL")
    ok(release(client, book["path"], action="archive"), 204)
    assert see(NOBODY) == 404


def test_paid_and_mature_work_stay_closed(client, book):
    fan = reader("fan@example.com")
    ok(go(client, book["path"], book["chapters"][1], access="paid"), 204)
    url = f"{book['url']}/chapters/{book['chapters'][1]}"
    shut = ok(client.get(url, headers=fan))
    assert shut["chapter"]["locked"] and not shut["blocks"] and not shut["format"]
    assert client.get(url + "/media/audio", headers=fan).status_code == 403
    comment = dict(body="Hi", chapter_id=book["chapters"][1])
    assert (
        client.post(book["url"] + "/comments", json=comment, headers=fan).status_code
        == 403
    )
    ask = dict(email="fan@example.com")
    ok(client.post(book["path"] + "/invites", json=ask), 201)
    assert ok(client.get(url, headers=fan))["chapter"]["locked"]
    ok(client.post(book["path"] + "/invites", json=ask | {"source": "grant"}), 201)
    assert ok(client.get(url, headers=fan))["blocks"]
    v = ok(client.get(book["path"]))["card"]["version"]
    mature = dict(
        title="Moon", author="A", age_rating="mature", version=v, confirm=True
    )
    ok(client.put(book["path"], json=mature), 204)
    assert ok(client.get(book["url"], headers=fan))["gated"]
    assert client.get(url, headers=fan).status_code == 403
    assert ok(client.get(READING + "/search", headers=fan)) == []
    ok(
        client.put(
            READING + "/library/settings",
            json=dict(name="Fan", show_mature=True),
            headers=fan,
        ),
        204,
    )
    assert ok(client.get(url, headers=fan))["blocks"]
    assert len(ok(client.get(READING + "/search", headers=fan))) == 1


def test_progress_library_and_real_analytics(client, book, desk):
    fan = reader("fan@example.com")
    url = f"{book['url']}/chapters/{book['chapters'][0]}/progress"
    stats = lambda: ok(client.get(desk["studio"] + "/analytics"))["works"][0]  # noqa: E731
    assert (stats()["views"], stats()["readers"]) == (0, 0)
    assert ok(client.get(READING + "/discover"))["trending"] == []
    for who, at in ((fan, 0.4), (fan, 0.6), (NOBODY, 0.1), ({}, 1)):
        ok(client.put(url, json=dict(position=at), headers=who), 204)
    s = stats()
    assert (s["views"], s["readers"], s["completed"]) == (2, 2, 0)
    page = ok(client.get(book["url"], headers=fan))
    assert page["resume"] == book["chapters"][0]
    assert page["chapters"][0]["progress"] == 0.6
    assert page["work"]["recent_readers"] == 2
    ok(client.put(url, json=dict(position=1), headers=fan), 204)
    ok(client.put(url, json=dict(position=0.2), headers=fan), 204)
    assert stats()["completed"] == 1 and stats()["views"] == 2
    page = ok(client.get(book["url"], headers=fan))
    assert page["chapters"][0]["completed"] and page["resume"] == book["chapters"][1]
    mark = dict(chapter_id=book["chapters"][0], position=0.3)
    first = ok(client.put(book["url"] + "/bookmark", json=mark, headers=fan))
    again = mark | {"position": 0.5}
    assert ok(client.put(book["url"] + "/bookmark", json=again, headers=fan)) == first
    for _ in range(2):
        ok(client.put(book["url"] + "/bookmark", json={}, headers=fan))
        ok(client.put(book["url"] + "/like", headers=fan), 204)
        ok(client.put(READING + "/creators/moon-press/follow", headers=fan), 204)
    shelf = ok(client.get(READING + "/library", headers=fan))
    assert [len(shelf[k]) for k in ("history", "bookmarks", "following")] == [1, 2, 1]
    one = f"{book['path']}/chapters/{book['chapters'][0]}/release"
    ok(client.post(one, json=dict(action="unpublish")), 204)
    gone = ok(client.get(READING + "/library", headers=fan))
    assert (gone["history"], len(gone["bookmarks"])) == ([], 1)
    ok(go(client, book["path"], book["chapters"][0]), 204)
    ok(release(client, book["path"], action="unpublish"), 204)
    assert stats()["views"] == 2
    ok(release(client, book["path"]), 204)
    a = ok(client.get(desk["studio"] + "/analytics"))
    assert a["followers"] == a["days"][-1]["followers"] == stats()["likes"] == 1
    assert a["days"][-1]["views"] == 2 and len(a["days"]) == 30
    ok(
        client.put(
            READING + "/library/settings",
            json=dict(name="Fan", keep_history=False),
            headers=fan,
        ),
        204,
    )
    ok(client.delete(READING + "/library/history", headers=fan), 204)
    ok(client.put(url, json=dict(position=0.5), headers=fan), 204)
    assert ok(client.get(READING + "/library", headers=fan))["history"] == []
    ok(client.delete(READING + "/library/bookmarks", headers=fan), 204)
    assert ok(client.get(READING + "/library", headers=fan))["bookmarks"] == []
    assert client.get(READING + "/library", headers=NOBODY).status_code == 401


def test_comments_reports_and_moderation(client, book, desk):
    fan, other = reader("fan@example.com"), reader("troll@example.com")
    url = book["url"] + "/comments"
    new = reader("new@example.com", verified=False)
    assert client.post(url, json=dict(body="Hi"), headers=new).status_code == 403
    key = ok(client.post(url, json=dict(body="Buy pills"), headers=other), 201)
    ask = dict(reason="spam", comment_id=key)
    for _ in range(2):
        ok(client.post(book["url"] + "/reports", json=ask, headers=fan), 204)
    found = ok(client.get(desk["studio"] + "/reports"))
    assert len(found) == 1 and found[0]["comment"]["body"] == "Buy pills"
    ok(client.delete(f"{url}/{key}", headers=fan), 204)
    assert len(ok(client.get(url, headers=NOBODY))) == 1
    ok(client.post(f"{desk['studio']}/comments/{key}?action=hide"), 204)
    assert ok(client.get(url, headers=NOBODY)) == []
    ok(client.post(f"{desk['studio']}/reports/{found[0]['id']}/resolve"), 204)
    assert ok(client.get(desk["studio"] + "/reports")) == []
    assert client.get(desk["studio"] + "/reports", headers=fan).status_code == 404


def test_pages_cover_and_downloads(client, desk):
    card, path = make(client, desk, kind="manga", direction="rtl")
    key = ok(client.post(path + "/chapters", json=dict(title="One")), 201)
    vid = ok(client.post(f"{path}/chapters/{key}/pages", json=dict(count=2)), 201)
    put = f"{path}/chapters/{key}/versions/{vid}/pages"
    assert client.put(put + "/0", content=b"nope").status_code == 422
    ok(client.put(put + "/1", content=art((50, 50))), 204)
    assert go(client, path, key).status_code == 422
    ok(client.put(put + "/0", content=art()), 204)
    assert client.put(put + "/0", content=art()).status_code == 409
    asset = ok(
        client.post(
            desk["base"] + "/assets", files={"file": ("a.png", art(), "image/png")}
        ),
        201,
    )["id"]
    ok(client.put(f"{path}/cover?asset_id={asset}"), 204)
    assert release(client, path).status_code == 422
    ok(go(client, path, key), 204)
    ok(release(client, path), 204)
    url = f"{READING}/works/{card['slug']}"
    page = ok(client.get(f"{url}/chapters/{key}", headers=NOBODY))
    assert page["pages"] == [dict(width=60, height=90), dict(width=50, height=50)]
    assert client.get(url + "/cover", headers=NOBODY).content[:2] == b"\xff\xd8"
    image = client.get(f"{url}/chapters/{key}/media/0", headers=NOBODY)
    again = NOBODY | {"If-None-Match": image.headers["etag"]}
    assert client.get(f"{url}/chapters/{key}/media/0", headers=again).status_code == 304
    assert Image.open(io.BytesIO(image.content)).size == (60, 90)
    assert (
        client.get(f"{url}/chapters/{key}/media/9", headers=NOBODY).status_code == 404
    )
    get = lambda kind: client.get(f"{path}/export?kind={kind}")  # noqa: E731
    pack = zipfile.ZipFile(io.BytesIO(get("cbz").content))
    assert pack.namelist() == ["0001.png", "0002.png", "ComicInfo.xml"]
    assert b"YesAndRightToLeft" in pack.read("ComicInfo.xml")
    assert len(zipfile.ZipFile(io.BytesIO(get("zip").content)).namelist()) == 2
    pdf = get("pdf").content
    assert pdf[:4] == b"%PDF" and pdf.count(b"/Type /Page ") == 2
    assert get("epub").status_code == 422
    stop = f"{path}/chapters/{key}/release"
    ok(client.post(stop, json=dict(action="unpublish")), 204)
    hidden = client.get(f"{url}/chapters/{key}/media/0", headers=again)
    assert hidden.status_code == 404
    draft = ok(client.post(path + "/chapters", json=dict(title="Two")), 201)
    made = ok(client.post(f"{path}/chapters/{draft}/pages", json=dict(count=1)), 201)
    page = f"{path}/chapters/{draft}/versions/{made}/pages/0"
    ok(client.put(page, content=art()), 204)
    file = f"publishing/{draft}/{made}/0000.png"
    assert client.app.state.storage.exists(file)
    ok(client.delete(f"{path}/chapters/{draft}"), 204)
    assert not client.app.state.storage.exists(file)


def test_epub(client, book, tmp_path):
    data = client.get(book["path"] + "/export?kind=epub")
    assert data.status_code == 200, data.text
    pack = zipfile.ZipFile(io.BytesIO(data.content))
    assert pack.namelist()[0] == "mimetype"
    assert "One &amp; &lt;Only&gt;" in pack.read("OEBPS/c1.xhtml").decode()
    (tmp_path / "book.epub").write_bytes(data.content)


def test_episode_plays_in_ranges(client, motion):  # noqa: F811
    tenant, base, path, _, _ = motion
    ok(client.post(path + "/renders", json=dict(version=1, height=360)), 202)
    assert client.portal.call(render_one, client.app)
    job = ok(client.get(path))["renders"][0]["id"]
    card = ok(
        client.post(
            base + "/publications",
            json=dict(title="Ep", author="Ada", kind="animation"),
        ),
        201,
    )
    home = f"{base}/publications/{card['id']}"
    key = ok(client.post(home + "/chapters", json=dict(title="Pilot")), 201)
    ask = dict(animation_id=path.rsplit("/", 1)[1], render_id=job)
    vid = ok(client.post(f"{home}/chapters/{key}/video", json=ask), 201)
    media = f"{READING}/works/{card['slug']}/chapters/{key}/media/video?version={vid}"
    whole = client.get(media)
    assert whole.content[4:8] == b"ftyp"
    part = client.get(media, headers={"Range": "bytes=4-7"})
    assert (part.status_code, part.content) == (206, b"ftyp")
    assert part.headers["content-range"] == f"bytes 4-7/{len(whole.content)}"
    tail = client.get(media, headers={"Range": "bytes=-5"})
    assert tail.content == whole.content[-5:]
    far = client.get(media, headers={"Range": f"bytes={len(whole.content)}-"})
    assert far.status_code == 416
    export = client.get(f"{home}/export?kind=mp4&chapter_id={key}")
    assert export.content == whole.content


def test_roles_tenants_and_series(client, book, desk, tenant_factory):
    rival = tenant_factory(email="rival@example.com", slug="rival")
    them = {"X-Narrato-Dev-User": rival.email}
    for url in (book["path"], desk["home"], desk["studio"]):
        assert client.get(url, headers=them).status_code == 404
    taken = client.put(
        f"/api/v1/organizations/{rival.organization_id}/publishing/profile",
        json=dict(handle="moon-press", name="Fake"),
        headers=them,
    )
    assert taken.status_code == 409
    series = ok(client.post(desk["home"] + "/series", json=dict(title="Tides")), 201)
    v = ok(client.get(book["path"]))["card"]["version"]
    join = dict(
        title="Moon", author="A", version=v, confirm=True, series_id=series["id"]
    )
    ok(client.put(book["path"], json=join), 204)
    page = ok(client.get(READING + "/creators/moon-press", headers=NOBODY))
    assert page["series"][0]["works"][0]["slug"] == book["slug"]
    set_role(desk["tenant"], "writer")
    ok(client.post(desk["home"], json=dict(title="Draft", author="W")), 201)
    assert release(client, book["path"]).status_code == 403
    assert client.put(book["path"], json=join | {"version": v + 1}).status_code == 403
    set_role(desk["tenant"], "viewer")
    denied = client.post(desk["home"], json=dict(title="Draft", author="W"))
    assert denied.status_code == 403


def test_members_outside_the_workspace_are_ordinary_readers(client, book, desk):
    mate = reader("mate@example.com")
    with psycopg.connect(DATABASE_SYNC_URL) as db:
        db.execute(
            "INSERT INTO organization_memberships (organization_id, user_id, role) "
            "SELECT %s, id, 'reviewer' FROM users WHERE email = 'mate@example.com'",
            (desk["tenant"].organization_id,),
        )
    url = f"{book['url']}/chapters/{book['chapters'][0]}/progress"
    ok(client.put(url, json=dict(position=1), headers=mate), 204)
    assert ok(client.get(desk["studio"] + "/analytics"))["works"][0]["views"] == 0
    ok(release(client, book["path"], visibility="private"), 204)
    assert client.get(book["url"], headers=mate).status_code == 404
    assert ok(client.get(desk["studio"], headers=mate))["publications"] == []
    assert ok(client.get(desk["studio"] + "/analytics", headers=mate))["works"] == []


def test_reader_signup_needs_no_studio(session_client):
    ask = dict(
        full_name="Fan",
        email="fan@example.com",
        password="correct-horse-battery",
        accept_terms=True,
    )
    assert session_client.post("/api/v1/auth/register", json=ask).status_code == 422
    made = ok(
        session_client.post("/api/v1/auth/register", json=ask | {"reader": True}), 201
    )
    assert made["active_organization_id"] is None
    head = {"Authorization": f"Bearer {made['session_token']}"}
    shelf = ok(session_client.get(READING + "/library", headers=head))
    assert shelf["reader"]["name"] == "Fan"
