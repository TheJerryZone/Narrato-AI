from uuid import UUID

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_liveness_and_request_id(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "narrato-api",
        "version": "0.1.0",
    }
    assert UUID(response.headers["X-Request-ID"])


def test_readiness_with_database_and_unconfigured_redis(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "not_configured"},
    }


def test_readiness_returns_503_when_database_is_unreachable() -> None:
    settings = Settings(
        database_url="postgresql+psycopg://invalid:invalid@127.0.0.1:1/unavailable",
        app_env="test",
        auth_mode="session",
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unavailable", "redis": "not_configured"},
    }
    assert "Connection refused" not in response.text


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/not-a-route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


def test_cors_allows_only_configured_methods_and_exposes_request_id(
    client: TestClient,
) -> None:
    response = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization,Content-Type,X-Request-ID",
        },
    )

    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert response.headers["Access-Control-Allow-Methods"] == (
        "GET, POST, PATCH, PUT, DELETE, OPTIONS"
    )
    assert "Authorization" in response.headers["Access-Control-Allow-Headers"]
    assert "X-Request-ID" in response.headers["Access-Control-Allow-Headers"]
    actual_request = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert actual_request.headers["Access-Control-Expose-Headers"] == "X-Request-ID"
