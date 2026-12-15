import psycopg
from fastapi.testclient import TestClient

from tests.conftest import DATABASE_SYNC_URL
from tests.test_phase02_auth import _PASSWORD, _authorization, _register


def test_organization_creation_and_active_organization(
    session_client: TestClient,
) -> None:
    first = _register(session_client, "avery@example.test")
    second = session_client.post(
        "/api/v1/organizations",
        json={
            "name": "Second Studio",
            "organization_type": "game_studio",
            "description": "A second organization",
            "website": "https://example.test",
            "country": "US",
        },
        headers=_authorization(first["session_token"]),
    )
    assert second.status_code == 201
    second_organization = second.json()
    assert second_organization["organization_type"] == "game_studio"
    assert second_organization["role"] == "owner"
    assert second_organization["pending_invitation_count"] == 0
    organizations = session_client.get(
        "/api/v1/organizations",
        headers=_authorization(first["session_token"]),
    )
    assert organizations.status_code == 200
    assert len(organizations.json()) == 2

    me = session_client.get(
        "/api/v1/me", headers=_authorization(first["session_token"])
    )
    assert me.json()["active_organization_id"] == second_organization["id"]
    assert len(me.json()["organizations"]) == 2

    switched = session_client.put(
        "/api/v1/me/active-organization",
        json={"organization_id": first["active_organization_id"]},
        headers=_authorization(first["session_token"]),
    )
    assert switched.status_code == 200
    assert (
        session_client.get(
            "/api/v1/me", headers=_authorization(first["session_token"])
        ).json()["active_organization_id"]
        == first["active_organization_id"]
    )
    activity = session_client.get(
        f"/api/v1/organizations/{first['active_organization_id']}/activity",
        headers=_authorization(first["session_token"]),
    )
    assert activity.status_code == 200
    assert "organization.created" in {
        item["action"] for item in activity.json()["items"]
    }
    invalid_activity_limit = session_client.get(
        f"/api/v1/organizations/{first['active_organization_id']}/activity",
        params={"limit": 51},
        headers=_authorization(first["session_token"]),
    )
    assert invalid_activity_limit.status_code == 422


def test_foreign_organization_is_hidden_and_editor_cannot_update(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    other = _register(session_client, "other@example.test")
    foreign = session_client.get(
        f"/api/v1/organizations/{other['active_organization_id']}",
        headers=_authorization(owner["session_token"]),
    )
    assert foreign.status_code == 404
    foreign_update = session_client.patch(
        f"/api/v1/organizations/{other['active_organization_id']}",
        json={"description": "Not visible"},
        headers=_authorization(owner["session_token"]),
    )
    assert foreign_update.status_code == 404
    foreign_switch = session_client.put(
        "/api/v1/me/active-organization",
        json={"organization_id": other["active_organization_id"]},
        headers=_authorization(owner["session_token"]),
    )
    assert foreign_switch.status_code == 404

    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            UPDATE organization_memberships
            SET role = 'editor'
            WHERE organization_id = %s AND user_id = %s
            """,
            (owner["active_organization_id"], owner["user"]["id"]),
        )
    denied = session_client.patch(
        f"/api/v1/organizations/{owner['active_organization_id']}",
        json={"description": "Not allowed"},
        headers=_authorization(owner["session_token"]),
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "permission_denied"


def test_organization_patch_validates_and_clears_nullable_fields(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    organization_id = owner["active_organization_id"]
    for payload in (
        {"timezone": "Mars/Olympus"},
        {"country": "usa"},
        {"website": "javascript:alert(1)"},
        {"name": None},
        {"preferred_language": "en_US"},
    ):
        response = session_client.patch(
            f"/api/v1/organizations/{organization_id}",
            json=payload,
            headers=_authorization(owner["session_token"]),
        )
        assert response.status_code == 422

    updated = session_client.patch(
        f"/api/v1/organizations/{organization_id}",
        json={"description": None, "country": "CA", "preferred_language": "fr-CA"},
        headers=_authorization(owner["session_token"]),
    )
    assert updated.status_code == 200
    assert updated.json()["description"] is None
    assert updated.json()["country"] == "CA"
    assert updated.json()["preferred_language"] == "fr-CA"


def test_logo_upload_magic_bytes_size_and_readback(session_client: TestClient) -> None:
    owner = _register(session_client, "owner@example.test")
    organization_id = owner["active_organization_id"]
    headers = _authorization(owner["session_token"])
    png = b"\x89PNG\r\n\x1a\n"
    uploaded = session_client.put(
        f"/api/v1/organizations/{organization_id}/logo",
        files={"file": ("mark.png", png, "image/png")},
        headers=headers,
    )
    assert uploaded.status_code == 204

    image = session_client.get(
        f"/api/v1/organizations/{organization_id}/logo", headers=headers
    )
    assert image.status_code == 200
    assert image.content == png
    assert image.headers["content-type"] == "image/png"
    assert image.headers["cache-control"] == "private, max-age=300"
    assert image.headers["x-content-type-options"] == "nosniff"

    unsupported = session_client.put(
        f"/api/v1/organizations/{organization_id}/logo",
        files={"file": ("mark.svg", b"<svg/>", "image/svg+xml")},
        headers=headers,
    )
    assert unsupported.status_code == 415
    text_file = session_client.put(
        f"/api/v1/organizations/{organization_id}/logo",
        files={"file": ("mark.txt", b"not an image", "text/plain")},
        headers=headers,
    )
    assert text_file.status_code == 415
    too_large = session_client.put(
        f"/api/v1/organizations/{organization_id}/logo",
        files={"file": ("large.png", png + b"x" * 1_048_577, "image/png")},
        headers=headers,
    )
    assert too_large.status_code == 413

    deleted = session_client.delete(
        f"/api/v1/organizations/{organization_id}/logo", headers=headers
    )
    assert deleted.status_code == 204
    missing = session_client.get(
        f"/api/v1/organizations/{organization_id}/logo", headers=headers
    )
    assert missing.status_code == 404


def test_viewer_cannot_upload_logo(session_client: TestClient) -> None:
    owner = _register(session_client, "owner@example.test")
    viewer = _register(session_client, "viewer@example.test")
    organization_id = owner["active_organization_id"]
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        workspace_id = connection.execute(
            """
            SELECT id FROM workspaces
            WHERE organization_id = %s AND is_default
            """,
            (organization_id,),
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO organization_memberships (organization_id, user_id, role)
            VALUES (%s, %s, 'viewer')
            """,
            (organization_id, viewer["user"]["id"]),
        )
        connection.execute(
            """
            INSERT INTO workspace_memberships (workspace_id, organization_id, user_id)
            VALUES (%s, %s, %s)
            """,
            (workspace_id, organization_id, viewer["user"]["id"]),
        )
    organization = session_client.get(
        f"/api/v1/organizations/{organization_id}",
        headers=_authorization(viewer["session_token"]),
    )
    assert organization.status_code == 200
    assert organization.json()["pending_invitation_count"] is None
    response = session_client.put(
        f"/api/v1/organizations/{organization_id}/logo",
        files={"file": ("mark.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        headers=_authorization(viewer["session_token"]),
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_api_does_not_return_password_hash(session_client: TestClient) -> None:
    registered = _register(session_client, "private@example.test")
    assert "password_hash" not in str(registered)
    assert _PASSWORD not in str(registered)
