import re
from urllib.parse import unquote

import psycopg
from fastapi.testclient import TestClient

from app.email.sender import MemoryEmailSender
from tests.conftest import DATABASE_SYNC_URL
from tests.test_phase02_auth import _PASSWORD, _authorization, _register


def _latest_token(client: TestClient) -> str:
    sender: MemoryEmailSender = client.app.state.email_sender
    match = re.search(r"[?&]token=([^\s&]+)", sender.messages[-1].text)
    assert match is not None
    return unquote(match.group(1))


def _verify(client: TestClient, registered: dict[str, object]) -> None:
    response = client.post(
        "/api/v1/auth/verify-email", json={"token": _latest_token(client)}
    )
    assert response.status_code == 200


def _invite(
    client: TestClient,
    organization_id: str,
    owner_token: str,
    email: str,
    role: str = "writer",
) -> dict[str, object]:
    response = client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        json={"email": email, "role": role},
        headers=_authorization(owner_token),
    )
    assert response.status_code == 201
    return response.json()


def _add_member(
    organization_id: str,
    user_id: str,
    role: str,
) -> None:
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
            VALUES (%s, %s, %s)
            """,
            (organization_id, user_id, role),
        )
        connection.execute(
            """
            INSERT INTO workspace_memberships (workspace_id, organization_id, user_id)
            VALUES (%s, %s, %s)
            """,
            (workspace_id, organization_id, user_id),
        )


def _set_role(organization_id: str, user_id: str, role: str) -> None:
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            UPDATE organization_memberships SET role = %s
            WHERE organization_id = %s AND user_id = %s
            """,
            (role, organization_id, user_id),
        )


def test_invitation_lookup_resend_accept_and_reuse(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    _verify(session_client, owner)
    organization_id = owner["active_organization_id"]
    created = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "writer@example.test",
    )
    invitation_id = created["invitation"]["id"]
    old_token = _latest_token(session_client)
    preview = session_client.get(
        "/api/v1/invitations/lookup", params={"token": old_token}
    )
    assert preview.status_code == 200
    assert preview.json()["role"] == "writer"
    assert preview.json()["email"] == "writer@example.test"

    resent = session_client.post(
        f"/api/v1/organizations/{organization_id}/invitations/{invitation_id}/resend",
        headers=_authorization(owner["session_token"]),
    )
    assert resent.status_code == 200
    new_token = _latest_token(session_client)
    assert new_token != old_token
    assert (
        session_client.get(
            "/api/v1/invitations/lookup", params={"token": old_token}
        ).status_code
        == 404
    )

    mismatched_registration = session_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Wrong Writer",
            "email": "wrong@example.test",
            "password": _PASSWORD,
            "accept_terms": True,
            "invitation_token": new_token,
        },
    )
    assert mismatched_registration.status_code == 403
    assert mismatched_registration.json()["error"]["code"] == (
        "invitation_email_mismatch"
    )

    writer = _register(session_client, "writer@example.test")
    _verify(session_client, writer)
    mismatch = session_client.post(
        "/api/v1/invitations/accept",
        json={"token": new_token},
        headers=_authorization(owner["session_token"]),
    )
    assert mismatch.status_code == 403
    assert mismatch.json()["error"]["code"] == "invitation_email_mismatch"

    accepted = session_client.post(
        "/api/v1/invitations/accept",
        json={"token": new_token},
        headers=_authorization(writer["session_token"]),
    )
    assert accepted.status_code == 200
    assert accepted.json()["organization_id"] == organization_id
    membership = session_client.get(
        "/api/v1/me", headers=_authorization(writer["session_token"])
    ).json()["organizations"]
    member_organization = next(
        item for item in membership if item["id"] == organization_id
    )
    assert member_organization["role"] == "writer"
    assert member_organization["workspaces"][0]["is_default"] is True
    members = session_client.get(
        f"/api/v1/organizations/{organization_id}/members",
        headers=_authorization(writer["session_token"]),
    )
    assert members.status_code == 200
    assert [item["role"] for item in members.json()] == ["owner", "writer"]
    workspace_id = member_organization["workspaces"][0]["id"]
    assert (
        session_client.get(
            f"/api/v1/workspaces/{workspace_id}/universes",
            headers=_authorization(writer["session_token"]),
        ).status_code
        == 200
    )

    reused = session_client.post(
        "/api/v1/invitations/accept",
        json={"token": new_token},
        headers=_authorization(writer["session_token"]),
    )
    assert reused.status_code == 409
    assert reused.json()["error"]["code"] == "invitation_already_accepted"


def test_register_with_invitation_creates_verified_member_without_new_org(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    _verify(session_client, owner)
    organization_id = owner["active_organization_id"]
    invitation = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "new-writer@example.test",
    )
    token = _latest_token(session_client)
    sender: MemoryEmailSender = session_client.app.state.email_sender
    message_count = len(sender.messages)

    registered = session_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "New Writer",
            "email": "new-writer@example.test",
            "password": _PASSWORD,
            "accept_terms": True,
            "invitation_token": token,
        },
    )
    assert registered.status_code == 201
    assert registered.json()["email_delivery"] is None
    assert registered.json()["user"]["email_verified"] is True
    assert len(sender.messages) == message_count
    organizations = session_client.get(
        "/api/v1/me",
        headers=_authorization(registered.json()["session_token"]),
    ).json()["organizations"]
    assert len(organizations) == 1
    assert organizations[0]["id"] == organization_id
    assert organizations[0]["role"] == "writer"

    accepted_lookup = session_client.get(
        "/api/v1/invitations/lookup", params={"token": token}
    )
    assert accepted_lookup.status_code == 409
    assert invitation["invitation"]["status"] == "pending"


def test_invitation_duplicates_existing_members_and_permissions(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    _verify(session_client, owner)
    organization_id = owner["active_organization_id"]
    existing_member = _register(session_client, "member@example.test")
    _verify(session_client, existing_member)
    member_invitation = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "member@example.test",
    )
    member_invitation_token = _latest_token(session_client)
    _add_member(organization_id, existing_member["user"]["id"], "editor")

    accepted_existing = session_client.post(
        "/api/v1/invitations/accept",
        json={"token": member_invitation_token},
        headers=_authorization(existing_member["session_token"]),
    )
    assert accepted_existing.status_code == 200
    assert accepted_existing.json()["organization_id"] == organization_id
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        membership_count = connection.execute(
            """
            SELECT count(*) FROM organization_memberships
            WHERE organization_id = %s AND user_id = %s
            """,
            (organization_id, existing_member["user"]["id"]),
        ).fetchone()[0]
    assert membership_count == 1

    already_member = session_client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        json={"email": "member@example.test", "role": "writer"},
        headers=_authorization(owner["session_token"]),
    )
    assert already_member.status_code == 409
    assert already_member.json()["error"]["code"] == "already_member"

    created = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "pending@example.test",
    )
    duplicate = session_client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        json={"email": "PENDING@example.test", "role": "writer"},
        headers=_authorization(owner["session_token"]),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "invitation_pending"

    _set_role(organization_id, existing_member["user"]["id"], "administrator")
    for role in ("owner", "administrator"):
        denied = session_client.post(
            f"/api/v1/organizations/{organization_id}/invitations",
            json={"email": f"target-{role}@example.test", "role": role},
            headers=_authorization(existing_member["session_token"]),
        )
        assert denied.status_code == 403

    writer = _register(session_client, "writer@example.test")
    _add_member(organization_id, writer["user"]["id"], "writer")
    denied_writer = session_client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        json={"email": "target-writer@example.test", "role": "viewer"},
        headers=_authorization(writer["session_token"]),
    )
    assert denied_writer.status_code == 403
    assert denied_writer.json()["error"]["code"] == "permission_denied"
    assert created["invitation"]["status"] == "pending"
    assert member_invitation["invitation"]["status"] == "pending"


def test_invitation_decline_expiry_and_revocation(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    _verify(session_client, owner)
    organization_id = owner["active_organization_id"]

    declined_invitation = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "decline@example.test",
    )
    declined_token = _latest_token(session_client)
    declining_user = _register(session_client, "decline@example.test")
    decline = session_client.post(
        "/api/v1/invitations/decline",
        json={"token": declined_token},
        headers=_authorization(declining_user["session_token"]),
    )
    assert decline.status_code == 204
    assert (
        session_client.get(
            "/api/v1/invitations/lookup",
            params={"token": declined_token},
        ).status_code
        == 404
    )

    expired_invitation = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "expired@example.test",
    )
    expired_token = _latest_token(session_client)
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            "UPDATE invitations SET expires_at = now() - interval '1 second' WHERE id = %s",
            (expired_invitation["invitation"]["id"],),
        )
    expired = session_client.get(
        "/api/v1/invitations/lookup", params={"token": expired_token}
    )
    assert expired.status_code == 410
    expired_list = session_client.get(
        f"/api/v1/organizations/{organization_id}/invitations",
        params={"status": "expired"},
        headers=_authorization(owner["session_token"]),
    )
    assert expired_list.status_code == 200
    assert expired_list.json()[0]["status"] == "expired"
    organization = session_client.get(
        f"/api/v1/organizations/{organization_id}",
        headers=_authorization(owner["session_token"]),
    )
    assert organization.status_code == 200
    assert organization.json()["pending_invitation_count"] == 0
    resent_expired = session_client.post(
        f"/api/v1/organizations/{organization_id}/invitations/"
        f"{expired_invitation['invitation']['id']}/resend",
        headers=_authorization(owner["session_token"]),
    )
    assert resent_expired.status_code == 200
    renewed_token = _latest_token(session_client)
    assert renewed_token != expired_token
    assert (
        session_client.get(
            "/api/v1/invitations/lookup", params={"token": renewed_token}
        ).status_code
        == 200
    )

    revoked = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "revoked@example.test",
    )
    revoked_token = _latest_token(session_client)
    removed = session_client.delete(
        f"/api/v1/organizations/{organization_id}/invitations/"
        f"{revoked['invitation']['id']}",
        headers=_authorization(owner["session_token"]),
    )
    assert removed.status_code == 204
    assert (
        session_client.get(
            "/api/v1/invitations/lookup", params={"token": revoked_token}
        ).status_code
        == 404
    )
    assert declined_invitation["invitation"]["status"] == "pending"


def test_invitation_revocation_respects_role_rank(session_client: TestClient) -> None:
    owner = _register(session_client, "owner@example.test")
    _verify(session_client, owner)
    organization_id = owner["active_organization_id"]
    administrator = _register(session_client, "administrator@example.test")
    _verify(session_client, administrator)
    _add_member(
        organization_id,
        administrator["user"]["id"],
        "administrator",
    )
    invitations = [
        _invite(
            session_client,
            organization_id,
            owner["session_token"],
            f"invite-{role}@example.test",
            role,
        )
        for role in ("administrator", "owner")
    ]

    for invitation in invitations:
        path = (
            f"/api/v1/organizations/{organization_id}/invitations/"
            f"{invitation['invitation']['id']}"
        )
        denied = session_client.delete(
            path, headers=_authorization(administrator["session_token"])
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "permission_denied"
        revoked = session_client.delete(
            path, headers=_authorization(owner["session_token"])
        )
        assert revoked.status_code == 204


def test_invitation_send_limit_counts_creation_and_resends(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    _verify(session_client, owner)
    organization_id = owner["active_organization_id"]
    invitation = _invite(
        session_client,
        organization_id,
        owner["session_token"],
        "writer@example.test",
    )
    invitation_id = invitation["invitation"]["id"]

    for _ in range(4):
        resent = session_client.post(
            f"/api/v1/organizations/{organization_id}/invitations/"
            f"{invitation_id}/resend",
            headers=_authorization(owner["session_token"]),
        )
        assert resent.status_code == 200
    limited = session_client.post(
        f"/api/v1/organizations/{organization_id}/invitations/{invitation_id}/resend",
        headers=_authorization(owner["session_token"]),
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "too_many_attempts"
    assert int(limited.headers["Retry-After"]) > 0

    invitations = session_client.get(
        f"/api/v1/organizations/{organization_id}/invitations",
        headers=_authorization(owner["session_token"]),
    )
    assert invitations.status_code == 200
    assert invitations.json()[0]["send_count"] == 5


def test_role_management_and_member_removal_guards(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    editor = _register(session_client, "editor@example.test")
    _add_member(
        owner["active_organization_id"],
        editor["user"]["id"],
        "editor",
    )
    organization_id = owner["active_organization_id"]
    path = f"/api/v1/organizations/{organization_id}/members"

    self_change = session_client.patch(
        f"{path}/{owner['user']['id']}",
        json={"role": "viewer"},
        headers=_authorization(owner["session_token"]),
    )
    assert self_change.status_code == 403
    assert self_change.json()["error"]["code"] == "cannot_change_own_role"

    changed = session_client.patch(
        f"{path}/{editor['user']['id']}",
        json={"role": "writer"},
        headers=_authorization(owner["session_token"]),
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "writer"

    last_owner_leave = session_client.delete(
        f"{path}/{owner['user']['id']}",
        headers=_authorization(owner["session_token"]),
    )
    assert last_owner_leave.status_code == 409
    assert last_owner_leave.json()["error"]["code"] == "last_owner"

    editor_organizations = session_client.get(
        "/api/v1/me", headers=_authorization(editor["session_token"])
    ).json()["organizations"]
    workspace_id = next(
        item["workspaces"][0]["id"]
        for item in editor_organizations
        if item["id"] == organization_id
    )
    removed = session_client.delete(
        f"{path}/{editor['user']['id']}",
        headers=_authorization(owner["session_token"]),
    )
    assert removed.status_code == 204
    hidden = session_client.get(
        f"/api/v1/workspaces/{workspace_id}/universes",
        headers=_authorization(editor["session_token"]),
    )
    assert hidden.status_code == 404


def test_administrator_cannot_promote_to_admin_or_change_owner(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    administrator = _register(session_client, "administrator@example.test")
    writer = _register(session_client, "writer@example.test")
    organization_id = owner["active_organization_id"]
    _add_member(organization_id, administrator["user"]["id"], "administrator")
    _add_member(organization_id, writer["user"]["id"], "writer")
    members_path = f"/api/v1/organizations/{organization_id}/members"

    promoted = session_client.patch(
        f"{members_path}/{writer['user']['id']}",
        json={"role": "administrator"},
        headers=_authorization(administrator["session_token"]),
    )
    assert promoted.status_code == 403
    assert promoted.json()["error"]["code"] == "permission_denied"

    owner_change = session_client.patch(
        f"{members_path}/{owner['user']['id']}",
        json={"role": "writer"},
        headers=_authorization(administrator["session_token"]),
    )
    assert owner_change.status_code == 403
    assert owner_change.json()["error"]["code"] == "permission_denied"

    self_change = session_client.patch(
        f"{members_path}/{administrator['user']['id']}",
        json={"role": "writer"},
        headers=_authorization(administrator["session_token"]),
    )
    assert self_change.status_code == 403
    assert self_change.json()["error"]["code"] == "cannot_change_own_role"

    owner_removal = session_client.delete(
        f"{members_path}/{owner['user']['id']}",
        headers=_authorization(administrator["session_token"]),
    )
    assert owner_removal.status_code == 403
    assert owner_removal.json()["error"]["code"] == "permission_denied"
