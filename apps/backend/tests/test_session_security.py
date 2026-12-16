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
