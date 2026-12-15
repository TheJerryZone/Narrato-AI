from fastapi.testclient import TestClient

from tests.test_phase02_auth import _PASSWORD, _authorization, _register
from tests.test_phase02_invitations import _invite, _latest_token, _verify


def _event(
    client: TestClient,
    organization_id: str,
    token: str,
    action: str,
    target_id: str,
) -> dict[str, object]:
    response = client.get(
        f"/api/v1/organizations/{organization_id}/activity",
        headers=_authorization(token),
    )
    assert response.status_code == 200
    return next(
        item
        for item in response.json()["items"]
        if item["action"] == action and item["target_id"] == target_id
    )


def test_organization_activity_contains_display_metadata(
    session_client: TestClient,
) -> None:
    owner = _register(session_client, "owner@example.test")
    _verify(session_client, owner)
    organization_id = owner["active_organization_id"]
    owner_token = owner["session_token"]

    invitation = _invite(
        session_client,
        organization_id,
        owner_token,
        "writer@example.test",
    )
    writer_invitation_token = _latest_token(session_client)
    invitation_id = invitation["invitation"]["id"]
    assert _event(
        session_client,
        organization_id,
        owner_token,
        "member.invited",
        invitation_id,
    )["metadata"] == {
        "email": "writer@example.test",
        "role": "writer",
        "role_name": "Writer",
    }

    writer = _register(session_client, "writer@example.test")
    _verify(session_client, writer)
    accepted = session_client.post(
        "/api/v1/invitations/accept",
        json={"token": writer_invitation_token},
        headers=_authorization(writer["session_token"]),
    )
    assert accepted.status_code == 200
    assert _event(
        session_client,
        organization_id,
        owner_token,
        "invitation.accepted",
        invitation_id,
    )["metadata"] == {"role": "writer", "role_name": "Writer"}

    registration_invite = _invite(
        session_client,
        organization_id,
        owner_token,
        "new-member@example.test",
    )
    registration_token = _latest_token(session_client)
    registered = session_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Riley Member",
            "email": "new-member@example.test",
            "password": _PASSWORD,
            "accept_terms": True,
            "invitation_token": registration_token,
        },
    )
    assert registered.status_code == 201
    assert _event(
        session_client,
        organization_id,
        owner_token,
        "invitation.accepted",
        registration_invite["invitation"]["id"],
    )["metadata"] == {"role": "writer", "role_name": "Writer"}

    revoked_invite = _invite(
        session_client,
        organization_id,
        owner_token,
        "revoked@example.test",
    )
    revoked = session_client.delete(
        f"/api/v1/organizations/{organization_id}/invitations/"
        f"{revoked_invite['invitation']['id']}",
        headers=_authorization(owner_token),
    )
    assert revoked.status_code == 204
    assert _event(
        session_client,
        organization_id,
        owner_token,
        "invitation.revoked",
        revoked_invite["invitation"]["id"],
    )["metadata"] == {"email": "revoked@example.test"}

    changed = session_client.patch(
        f"/api/v1/organizations/{organization_id}/members/{writer['user']['id']}",
        json={"role": "editor"},
        headers=_authorization(owner_token),
    )
    assert changed.status_code == 200
    assert _event(
        session_client,
        organization_id,
        owner_token,
        "member.role_changed",
        writer["user"]["id"],
    )["metadata"] == {
        "member_name": "Avery Writer",
        "from": "writer",
        "from_name": "Writer",
        "to": "editor",
        "to_name": "Editor",
    }

    removed = session_client.delete(
        f"/api/v1/organizations/{organization_id}/members/{writer['user']['id']}",
        headers=_authorization(writer["session_token"]),
    )
    assert removed.status_code == 204
    assert _event(
        session_client,
        organization_id,
        owner_token,
        "member.removed",
        writer["user"]["id"],
    )["metadata"] == {"member_name": "Avery Writer"}
