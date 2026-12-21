from uuid import uuid4

from pydantic import BaseModel


def test_startup_without_integrations_creates_audio_directory(app, client):
    assert app.state.settings.audio_storage_path.is_dir()
    for path in ("/api/v1/health", "/health"):
        response = client.get(path)
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"]["status"] == "ok"
        assert body["request_id"] == response.headers["X-Request-ID"]


def test_meetings_are_empty_without_persistence(client):
    response = client.get("/api/v1/meetings")
    assert response.status_code == 200
    assert response.json()["data"] == []


def test_unknown_meeting_returns_standard_error(client):
    response = client.get(f"/api/v1/meetings/{uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "HTTP_404"
    assert response.json()["success"] is False


def test_invalid_id_returns_validation_envelope(client):
    response = client.get("/api/v1/meetings/not-a-uuid")
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["details"][0]["field"] == "path.meeting_id"
    assert "not-a-uuid" not in response.text


def test_unknown_route_uses_envelope(client):
    response = client.get("/api/v1/missing")
    assert response.status_code == 404
    assert response.json()["success"] is False


def test_cors_preflight_for_allowed_origin(client):
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5000"


def test_cors_disallows_unknown_origin(client):
    response = client.get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
    assert "access-control-allow-origin" not in response.headers


def test_deployed_frontend_is_allowed_with_existing_cors_configuration(client):
    response = client.options(
        "/api/v1/meeting-rag/ask",
        headers={
            "Origin": "https://z-meet-sable.vercel.app",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://z-meet-sable.vercel.app"


def test_unexpected_errors_are_sanitized_and_include_cors(app, client):
    @app.get("/test-error", include_in_schema=False)
    def fail():
        raise RuntimeError("private-provider-key")

    response = client.get("/test-error", headers={"Origin": "http://localhost:5000"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "private-provider-key" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:5000"
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


def test_validation_does_not_echo_sensitive_body(app, client):
    class Payload(BaseModel):
        count: int

    @app.post("/test-validation", include_in_schema=False)
    def validate(payload: Payload):
        return payload

    response = client.post("/test-validation", json={"count": "private-value"})
    assert response.status_code == 422
    assert "private-value" not in response.text
