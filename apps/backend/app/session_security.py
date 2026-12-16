from __future__ import annotations

import hmac

ALLOWED_DASHBOARD_ORIGINS = frozenset({
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
})


def validate_local_session(
    supplied_token: str,
    expected_token: str,
    origin: str | None = None,
) -> tuple[bool, str]:
    """Validate the per-launch browser secret and, when present, its origin."""
    if not expected_token:
        return False, "session_unavailable"
    if origin and origin not in ALLOWED_DASHBOARD_ORIGINS:
        return False, "origin_not_allowed"
    if not supplied_token or not hmac.compare_digest(supplied_token, expected_token):
        return False, "invalid_session"
    return True, "ok"
