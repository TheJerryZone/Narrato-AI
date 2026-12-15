from fastapi.testclient import TestClient

from app.main import create_app


def test_unhandled_exception_returns_request_id_envelope() -> None:
    test_app = create_app()

    @test_app.get("/test/unhandled")
    async def raise_unhandled() -> None:
        raise RuntimeError("private exception detail")

    with TestClient(test_app, raise_server_exceptions=False) as client:
        response = client.get("/test/unhandled")

    assert response.status_code == 500
    payload = response.json()["error"]
    assert payload["code"] == "internal_error"
    assert payload["request_id"] == response.headers["X-Request-ID"]
    assert "private exception detail" not in response.text
