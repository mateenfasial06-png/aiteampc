from __future__ import annotations

from datetime import datetime, timezone

from .database import get_connection

PROTECTED_ACTIONS = {
    "send_email",
    "send_whatsapp",
    "send_linkedin_message",
    "publish_public_content",
    "delete_important_files",
    "overwrite_outside_approved_workspace",
    "install_software",
    "change_system_settings",
    "change_security_settings",
    "modify_credentials_or_api_secrets",
    "purchase_or_payment",
    "financial_transfer",
    "live_trade",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_system_state() -> dict[str, bool]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT key, value FROM system_state WHERE key IN (?, ?)",
            ("automation_enabled", "emergency_stop"),
        ).fetchall()
    values = {row["key"]: row["value"] for row in rows}
    # Fail closed: automation is off and emergency stop is active until explicitly
    # configured by a future authenticated control surface.
    return {
        "automation_enabled": values.get("automation_enabled", "false") == "true",
        "emergency_stop": values.get("emergency_stop", "true") != "false",
    }


def activate_emergency_stop() -> dict[str, bool]:
    now = utc_now()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO system_state(key, value, updated_at) VALUES (?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            ("emergency_stop", "true", now),
        )
        connection.execute(
            """INSERT INTO system_state(key, value, updated_at) VALUES (?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            ("automation_enabled", "false", now),
        )
    return get_system_state()


def action_requires_approval(action_name: str) -> bool:
    return action_name in PROTECTED_ACTIONS


def clear_emergency_stop() -> dict[str, bool]:
    """Persist an explicit owner reset; automation remains disabled."""
    now = utc_now()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO system_state(key, value, updated_at) VALUES (?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            ("emergency_stop", "false", now),
        )
        connection.execute(
            """INSERT INTO system_state(key, value, updated_at) VALUES (?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            ("automation_enabled", "false", now),
        )
    return get_system_state()


def require_emergency_stop_inactive(action: str) -> None:
    """Guard legacy direct-action routes until they are fully registry-backed."""
    if get_system_state()["emergency_stop"]:
        raise PermissionError(f"{action} is blocked while Emergency Stop is active.")
