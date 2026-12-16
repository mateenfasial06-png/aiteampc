from __future__ import annotations

from app.session_security import validate_local_session


def test_valid_local_session_is_accepted():
    assert validate_local_session("secret-token", "secret-token") == (True, "ok")


def test_missing_or_wrong_token_is_rejected():
    assert validate_local_session("", "secret-token") == (False, "invalid_session")
    assert validate_local_session("wrong", "secret-token") == (False, "invalid_session")


def test_missing_server_secret_fails_closed():
    assert validate_local_session("secret-token", "") == (False, "session_unavailable")


def test_only_known_dashboard_origins_are_accepted():
    assert validate_local_session(
        "secret-token", "secret-token", "http://127.0.0.1:5500"
    ) == (True, "ok")
    assert validate_local_session(
        "secret-token", "secret-token", "https://attacker.example"
    ) == (False, "origin_not_allowed")

def test_api_middleware_requires_token_and_valid_origin(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.delenv("AI_ARMY_TEST_MODE", raising=False)
    monkeypatch.setenv("AI_ARMY_SESSION_TOKEN", "test-session-secret")

    with TestClient(app) as client:
        assert client.get("/api/v1/agents").status_code == 401
        allowed = client.get(
            "/api/v1/agents",
            headers={
                "X-AI-Army-Session": "test-session-secret",
                "Origin": "http://127.0.0.1:5500",
            },
        )
        assert allowed.status_code == 200
        blocked = client.get(
            "/api/v1/agents",
            headers={
                "X-AI-Army-Session": "test-session-secret",
                "Origin": "https://untrusted.example",
            },
        )
        assert blocked.status_code == 403
        assert client.get("/api/v1/health").status_code == 200


def test_dashboard_preflight_allows_session_header(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.delenv("AI_ARMY_TEST_MODE", raising=False)
    monkeypatch.setenv("AI_ARMY_SESSION_TOKEN", "test-session-secret")

    with TestClient(app) as client:
        response = client.options(
            "/api/v1/agents",
            headers={
                "Origin": "http://127.0.0.1:5500",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "x-ai-army-session",
            },
        )
    assert response.status_code == 200
    assert "x-ai-army-session" in response.headers.get("access-control-allow-headers", "").lower()
