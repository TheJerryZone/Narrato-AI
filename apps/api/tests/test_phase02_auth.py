import re
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.api.v1 import auth as auth_module
from app.auth.passwords import hash_password
from app.auth.rate_limit import MemoryRateLimiter, rate_limit_key
from app.auth.tokens import hash_token
from app.email.sender import DisabledEmailSender, MemoryEmailSender
from tests.conftest import DATABASE_SYNC_URL

_PASSWORD = "correct-horse-battery"


def _register(client: TestClient, email: str) -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Avery Writer",
            "email": email,
            "password": _PASSWORD,
            "accept_terms": True,
            "organization": {
                "name": "Northstar Studio",
                "organization_type": "independent_studio",
            },
        },
    )
    assert response.status_code == 201
    return response.json()


def _email_token(client: TestClient) -> str:
    sender: MemoryEmailSender = client.app.state.email_sender
    match = re.search(r"[?&]token=([^\s&]+)", sender.messages[-1].text)
    assert match is not None
    return unquote(match.group(1))


def _authorization(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_creates_session_and_verification_email(
    session_client: TestClient,
) -> None:
    result = _register(session_client, "avery@example.test")
    sender: MemoryEmailSender = session_client.app.state.email_sender

    assert result["remember"] is False
    assert result["user"]["email"] == "avery@example.test"
    assert result["user"]["email_verified"] is False
    assert result["email_delivery"] == "sent"
    assert len(sender.messages) == 1
    assert "session_token" not in sender.messages[0].text

    me = session_client.get(
        "/api/v1/me", headers=_authorization(result["session_token"])
    )
    assert me.status_code == 200
    organization = me.json()["organizations"][0]
    assert organization["role"] == "owner"
    assert organization["workspaces"][0]["is_default"] is True
    assert me.json()["active_organization_id"] == result["active_organization_id"]

    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        password_hash = connection.execute(
            "SELECT password_hash FROM users WHERE email = %s",
            ("avery@example.test",),
        ).fetchone()[0]
    assert password_hash.startswith("$argon2id$")
    assert password_hash not in str(result)


def test_email_failure_does_not_roll_back_registration(
    session_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    sender: MemoryEmailSender = session_client.app.state.email_sender

    async def fail_send(_message: object) -> None:
        raise RuntimeError("mail transport unavailable")

    sender.send = fail_send
    result = session_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Avery Writer",
            "email": "private@example.test",
            "password": _PASSWORD,
            "accept_terms": True,
            "organization": {
                "name": "Northstar Studio",
                "organization_type": "independent_studio",
            },
        },
    )
    assert result.status_code == 201
    assert result.json()["email_delivery"] == "failed"
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        assert connection.execute(
            "SELECT 1 FROM users WHERE email = %s", ("private@example.test",)
        ).fetchone()
    assert "private@example.test" not in caplog.text
    assert result.json()["session_token"] not in caplog.text


def test_disabled_email_reports_disabled_without_failing_registration(
    session_client: TestClient,
) -> None:
    session_client.app.state.email_sender = DisabledEmailSender()
    result = session_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Avery Writer",
            "email": "disabled@example.test",
            "password": _PASSWORD,
            "accept_terms": True,
            "organization": {
                "name": "Northstar Studio",
                "organization_type": "independent_studio",
            },
        },
    )
    assert result.status_code == 201
    assert result.json()["email_delivery"] == "disabled"


def test_register_rate_limit_is_per_client_ip(session_client: TestClient) -> None:
    payload = {
        "full_name": "Avery Writer",
        "password": _PASSWORD,
        "accept_terms": True,
        "organization": {
            "name": "Northstar Studio",
            "organization_type": "independent_studio",
        },
    }
    for index in range(10):
        response = session_client.post(
            "/api/v1/auth/register",
            json={**payload, "email": f"writer-{index}@example.test"},
        )
        assert response.status_code == 201
    limited = session_client.post(
        "/api/v1/auth/register",
        json={**payload, "email": "writer-10@example.test"},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "too_many_attempts"


def test_register_validates_password_terms_and_organization_path(
    session_client: TestClient,
) -> None:
    base = {
        "full_name": "Avery",
        "email": "avery@example.test",
        "password": _PASSWORD,
        "accept_terms": True,
        "organization": {
            "name": "Northstar Studio",
            "organization_type": "independent_studio",
        },
    }
    invalid_payloads = [
        {**base, "password": "short"},
        {**base, "password": "avery@example.test"},
        {key: value for key, value in base.items() if key != "accept_terms"},
        {key: value for key, value in base.items() if key != "organization"},
        {
            **base,
            "invitation_token": "not-a-real-token",
        },
    ]
    for payload in invalid_payloads:
        response = session_client.post("/api/v1/auth/register", json=payload)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_duplicate_registration_is_case_insensitive(
    session_client: TestClient,
) -> None:
    _register(session_client, "avery@example.test")
    response = session_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Another Avery",
            "email": "AVERY@EXAMPLE.TEST",
            "password": _PASSWORD,
            "accept_terms": True,
            "organization": {
                "name": "Another Studio",
                "organization_type": "independent_studio",
            },
        },
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_login_lockout_counts_failures_before_verifying_password(
    session_client: TestClient,
) -> None:
    _register(session_client, "avery@example.test")
    for _ in range(5):
        response = session_client.post(
            "/api/v1/auth/login",
            json={"email": "avery@example.test", "password": "incorrect-password"},
        )
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "invalid_credentials"

    blocked = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": _PASSWORD},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "too_many_attempts"
    assert int(blocked.headers["Retry-After"]) > 0

    unknown = session_client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@example.test", "password": "incorrect-password"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["code"] == "invalid_credentials"


def test_exhausted_ip_does_not_charge_another_ip_victim_email(
    session_client: TestClient,
) -> None:
    _register(session_client, "victim@example.test")
    victim_ip = "203.0.113.10"
    exhausted_ip = "203.0.113.20"

    for _ in range(4):
        failed = session_client.post(
            "/api/v1/auth/login",
            headers={"X-Narrato-Client-IP": victim_ip},
            json={"email": "victim@example.test", "password": "incorrect-password"},
        )
        assert failed.status_code == 401

    for attempt in range(30):
        failed = session_client.post(
            "/api/v1/auth/login",
            headers={"X-Narrato-Client-IP": exhausted_ip},
            json={
                "email": f"attacker-{attempt}@example.test",
                "password": "incorrect-password",
            },
        )
        assert failed.status_code == 401

    blocked = session_client.post(
        "/api/v1/auth/login",
        headers={"X-Narrato-Client-IP": exhausted_ip},
        json={"email": "victim@example.test", "password": _PASSWORD},
    )
    assert blocked.status_code == 429

    successful = session_client.post(
        "/api/v1/auth/login",
        headers={"X-Narrato-Client-IP": "203.0.113.30"},
        json={"email": "victim@example.test", "password": _PASSWORD},
    )
    assert successful.status_code == 200


def test_login_rejects_password_changed_after_verification(
    session_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _register(session_client, "avery@example.test")
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        user_id = connection.execute(
            "SELECT id FROM users WHERE email = %s", ("avery@example.test",)
        ).fetchone()[0]
        connection.execute("DELETE FROM user_sessions WHERE user_id = %s", (user_id,))

    original_verify = auth_module.verify_password
    replacement_hash = hash_password("replacement-password")

    def verify_then_change_hash(password: str, stored_hash: str) -> bool:
        verified = original_verify(password, stored_hash)
        with psycopg.connect(DATABASE_SYNC_URL) as connection:
            connection.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (replacement_hash, user_id),
            )
        return verified

    monkeypatch.setattr(auth_module, "verify_password", verify_then_change_hash)
    response = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": _PASSWORD},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        session_count = connection.execute(
            "SELECT count(*) FROM user_sessions WHERE user_id = %s", (user_id,)
        ).fetchone()[0]
    assert session_count == 0


def test_successful_login_resets_email_failure_counter(
    session_client: TestClient,
) -> None:
    _register(session_client, "avery@example.test")
    for _ in range(4):
        failed = session_client.post(
            "/api/v1/auth/login",
            json={"email": "avery@example.test", "password": "incorrect-password"},
        )
        assert failed.status_code == 401

    successful = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": _PASSWORD},
    )
    assert successful.status_code == 200

    for _ in range(5):
        failed = session_client.post(
            "/api/v1/auth/login",
            json={"email": "avery@example.test", "password": "incorrect-password"},
        )
        assert failed.status_code == 401
    blocked = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": _PASSWORD},
    )
    assert blocked.status_code == 429


def test_login_charges_limits_before_verification_and_resets_email_only(
    session_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _register(session_client, "avery@example.test")
    limiter = MemoryRateLimiter()
    operations: list[tuple[str, str]] = []
    original_hit = limiter.hit
    original_reset = limiter.reset
    original_verify = auth_module.verify_password

    async def record_hit(key: str, limit: int, window_s: int):
        operations.append(("hit", key))
        return await original_hit(key, limit, window_s)

    async def record_reset(key: str) -> None:
        operations.append(("reset", key))
        await original_reset(key)

    def record_verify(password: str, stored_hash: str) -> bool:
        operations.append(("verify", ""))
        return original_verify(password, stored_hash)

    limiter.hit = record_hit
    limiter.reset = record_reset
    session_client.app.state.rate_limiter = limiter
    monkeypatch.setattr(auth_module, "verify_password", record_verify)
    email_key = rate_limit_key("login-email", "avery@example.test")

    failed = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": "incorrect-password"},
    )
    assert failed.status_code == 401
    assert operations[0][0] == "hit"
    assert operations[0][1].startswith("login-ip:")
    assert operations[1] == ("hit", email_key)
    assert operations[2] == ("verify", "")

    operations.clear()
    successful = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": _PASSWORD},
    )
    assert successful.status_code == 200
    assert operations[0][0] == "hit"
    assert operations[0][1].startswith("login-ip:")
    assert operations[1] == ("hit", email_key)
    assert operations[2] == ("verify", "")
    assert operations[3] == ("reset", email_key)


def test_sessions_remember_revoke_and_logout(session_client: TestClient) -> None:
    registration = _register(session_client, "avery@example.test")
    login = session_client.post(
        "/api/v1/auth/login",
        json={
            "email": "avery@example.test",
            "password": _PASSWORD,
            "remember": True,
        },
    )
    assert login.status_code == 200
    remembered = login.json()
    expires_at = datetime.fromisoformat(remembered["session_expires_at"])
    assert expires_at - datetime.now(UTC) > timedelta(days=29)

    sessions = session_client.get(
        "/api/v1/auth/sessions",
        headers=_authorization(registration["session_token"]),
    )
    assert sessions.status_code == 200
    assert len(sessions.json()) == 2
    remembered_session = next(
        item for item in sessions.json() if item["remember"] is True
    )
    revoked = session_client.delete(
        f"/api/v1/auth/sessions/{remembered_session['id']}",
        headers=_authorization(registration["session_token"]),
    )
    assert revoked.status_code == 204
    assert (
        session_client.get(
            "/api/v1/me", headers=_authorization(remembered["session_token"])
        ).status_code
        == 401
    )

    logout = session_client.post(
        "/api/v1/auth/logout",
        headers=_authorization(registration["session_token"]),
    )
    assert logout.status_code == 204
    assert (
        session_client.get(
            "/api/v1/me", headers=_authorization(registration["session_token"])
        ).status_code
        == 401
    )


def test_inactive_users_cannot_use_sessions_or_login(
    session_client: TestClient,
) -> None:
    registration = _register(session_client, "avery@example.test")
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            "UPDATE users SET is_active = false WHERE email = %s",
            ("avery@example.test",),
        )

    authenticated = session_client.get(
        "/api/v1/me", headers=_authorization(registration["session_token"])
    )
    assert authenticated.status_code == 401
    invalid_login = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": _PASSWORD},
    )
    assert invalid_login.status_code == 401
    assert invalid_login.json()["error"]["code"] == "invalid_credentials"


def test_verification_resend_rotates_and_consumes_tokens(
    session_client: TestClient,
) -> None:
    registration = _register(session_client, "avery@example.test")
    old_token = _email_token(session_client)
    resent = session_client.post(
        "/api/v1/auth/verify-email/resend",
        headers=_authorization(registration["session_token"]),
    )
    assert resent.status_code == 202
    assert resent.json() == {"delivery": "sent"}
    new_token = _email_token(session_client)
    assert new_token != old_token

    old_result = session_client.post(
        "/api/v1/auth/verify-email", json={"token": old_token}
    )
    assert old_result.status_code == 400
    assert old_result.json()["error"]["code"] == "token_invalid"

    verified = session_client.post(
        "/api/v1/auth/verify-email", json={"token": new_token}
    )
    assert verified.status_code == 200
    assert verified.json() == {"email_verified": True}
    reused = session_client.post("/api/v1/auth/verify-email", json={"token": new_token})
    assert reused.status_code == 400
    assert reused.json()["error"]["code"] == "token_invalid"
    already_verified = session_client.post(
        "/api/v1/auth/verify-email/resend",
        headers=_authorization(registration["session_token"]),
    )
    assert already_verified.status_code == 409
    assert already_verified.json()["error"]["code"] == "email_already_verified"


def test_verification_resend_rate_limit(session_client: TestClient) -> None:
    registration = _register(session_client, "avery@example.test")
    headers = _authorization(registration["session_token"])
    for _ in range(3):
        response = session_client.post(
            "/api/v1/auth/verify-email/resend", headers=headers
        )
        assert response.status_code == 202
    limited = session_client.post("/api/v1/auth/verify-email/resend", headers=headers)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "too_many_attempts"


def test_password_reset_is_non_enumerating_single_use_and_revokes_sessions(
    session_client: TestClient,
) -> None:
    registration = _register(session_client, "avery@example.test")
    sender: MemoryEmailSender = session_client.app.state.email_sender
    initial_messages = len(sender.messages)
    unknown = session_client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "unknown@example.test"},
    )
    assert unknown.status_code == 202
    assert unknown.json() == {}
    assert len(sender.messages) == initial_messages

    requested = session_client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "avery@example.test"},
    )
    assert requested.status_code == 202
    reset_token = _email_token(session_client)
    changed = session_client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "password": "new-correct-password"},
    )
    assert changed.status_code == 204

    reused = session_client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "password": "another-new-password"},
    )
    assert reused.status_code == 400
    assert reused.json()["error"]["code"] == "token_invalid"
    old_session = session_client.get(
        "/api/v1/me", headers=_authorization(registration["session_token"])
    )
    assert old_session.status_code == 401
    old_login = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": _PASSWORD},
    )
    assert old_login.status_code == 401
    new_login = session_client.post(
        "/api/v1/auth/login",
        json={"email": "avery@example.test", "password": "new-correct-password"},
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["email_verified"] is True


def test_password_reset_rate_limits_without_changing_response(
    session_client: TestClient,
) -> None:
    _register(session_client, "avery@example.test")
    sender: MemoryEmailSender = session_client.app.state.email_sender
    for _ in range(3):
        response = session_client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "avery@example.test"},
        )
        assert response.status_code == 202
        assert response.json() == {}
    message_count = len(sender.messages)

    limited = session_client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "avery@example.test"},
    )
    assert limited.status_code == 202
    assert limited.json() == {}
    assert len(sender.messages) == message_count

    unknown = session_client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "unknown@example.test"},
    )
    assert unknown.status_code == 202
    assert unknown.json() == {}
    assert len(sender.messages) == message_count


def test_session_records_validated_proxy_metadata(
    session_client: TestClient,
) -> None:
    response = session_client.post(
        "/api/v1/auth/register",
        headers={
            "X-Narrato-Client-IP": "203.0.113.7",
            "X-Narrato-Client-User-Agent": "trusted-agent",
        },
        json={
            "full_name": "Avery Writer",
            "email": "avery@example.test",
            "password": _PASSWORD,
            "accept_terms": True,
            "organization": {
                "name": "Northstar Studio",
                "organization_type": "independent_studio",
            },
        },
    )
    token = response.json()["session_token"]
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        metadata = connection.execute(
            """
            SELECT ip_address, user_agent FROM user_sessions
            WHERE token_hash = %s
            """,
            (hash_token(token),),
        ).fetchone()
    assert metadata == ("203.0.113.7", "trusted-agent")

    invalid_ip = session_client.post(
        "/api/v1/auth/register",
        headers={
            "X-Narrato-Client-IP": "not-an-ip",
            "X-Narrato-Client-User-Agent": "u" * 600,
        },
        json={
            "full_name": "Avery Writer",
            "email": "second@example.test",
            "password": _PASSWORD,
            "accept_terms": True,
            "organization": {
                "name": "Second Studio",
                "organization_type": "independent_studio",
            },
        },
    )
    invalid_hash = hash_token(invalid_ip.json()["session_token"])
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        invalid_metadata = connection.execute(
            "SELECT ip_address, user_agent FROM user_sessions WHERE token_hash = %s",
            (invalid_hash,),
        ).fetchone()
    assert invalid_metadata == ("unknown", "u" * 512)


def test_verification_and_reset_expired_tokens(
    session_client: TestClient,
) -> None:
    _register(session_client, "avery@example.test")
    verification_token = _email_token(session_client)
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            UPDATE email_verification_tokens
            SET expires_at = now() - interval '1 second'
            WHERE user_id = (SELECT id FROM users WHERE email = %s)
            """,
            ("avery@example.test",),
        )
    expired_verification = session_client.post(
        "/api/v1/auth/verify-email", json={"token": verification_token}
    )
    assert expired_verification.status_code == 400
    assert expired_verification.json()["error"]["code"] == "token_expired"

    session_client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "avery@example.test"},
    )
    reset_token = _email_token(session_client)
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            UPDATE password_reset_tokens
            SET expires_at = now() - interval '1 second'
            WHERE user_id = (SELECT id FROM users WHERE email = %s)
            """,
            ("avery@example.test",),
        )
    expired_reset = session_client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "password": "new-correct-password"},
    )
    assert expired_reset.status_code == 400
    assert expired_reset.json()["error"]["code"] == "token_expired"


def test_idle_sliding_and_absolute_session_expiry(
    session_client: TestClient,
) -> None:
    registration = _register(session_client, "avery@example.test")
    token_hash = hash_token(registration["session_token"])
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            UPDATE user_sessions
            SET last_seen_at = now() - interval '10 minutes',
                expires_at = now() + interval '1 hour'
            WHERE token_hash = %s
            """,
            (token_hash,),
        )
    refreshed = session_client.get(
        "/api/v1/me", headers=_authorization(registration["session_token"])
    )
    assert refreshed.status_code == 200
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        last_seen_at, expires_at = connection.execute(
            """
            SELECT last_seen_at, expires_at FROM user_sessions
            WHERE token_hash = %s
            """,
            (token_hash,),
        ).fetchone()
    assert last_seen_at > datetime.now(UTC) - timedelta(minutes=1)
    assert expires_at > datetime.now(UTC) + timedelta(hours=11)

    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            "UPDATE user_sessions SET expires_at = now() - interval '1 second' WHERE token_hash = %s",
            (token_hash,),
        )
    expired_idle = session_client.get(
        "/api/v1/me", headers=_authorization(registration["session_token"])
    )
    assert expired_idle.status_code == 401

    second = _register(session_client, "second@example.test")
    second_hash = hash_token(second["session_token"])
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        connection.execute(
            """
            UPDATE user_sessions
            SET absolute_expires_at = now() - interval '1 second'
            WHERE token_hash = %s
            """,
            (second_hash,),
        )
    expired_absolute = session_client.get(
        "/api/v1/me", headers=_authorization(second["session_token"])
    )
    assert expired_absolute.status_code == 401
