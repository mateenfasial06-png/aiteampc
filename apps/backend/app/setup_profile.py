from __future__ import annotations

import json
from typing import Any

from .database import get_connection
from .agents import get_agent_ids

PROFILE_KEY = "owner_profile"
DEFAULT_PROFILE: dict[str, Any] = {
    "display_name": "",
    "language": "roman_urdu",
    "response_style": "concise_stepwise",
    "primary_provider": "groq",
    "secondary_provider": "gemini",
    "enabled_agents": sorted(get_agent_ids()),
    "setup_completed": False,
    "use_feedback_personalization": True,
}

def validate_profile(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Profile must be an object.")
    allowed = set(DEFAULT_PROFILE)
    if set(payload) - allowed:
        raise ValueError("Profile contains unsupported fields.")
    name = payload.get("display_name", "")
    language = payload.get("language", "roman_urdu")
    style = payload.get("response_style", "concise_stepwise")
    primary = payload.get("primary_provider", "groq")
    secondary = payload.get("secondary_provider", "gemini")
    enabled = payload.get("enabled_agents", sorted(get_agent_ids()))
    completed = payload.get("setup_completed", True)
    use_feedback = payload.get("use_feedback_personalization", True)
    if not isinstance(name, str) or len(name.strip()) > 80:
        raise ValueError("Display name must be 0-80 characters.")
    if language not in {"roman_urdu", "english", "urdu"}:
        raise ValueError("Unsupported language preference.")
    if style not in {"concise_stepwise", "balanced", "detailed"}:
        raise ValueError("Unsupported response style.")
    if primary not in {"groq", "gemini"} or secondary not in {"groq", "gemini"} or primary == secondary:
        raise ValueError("Choose Groq and Gemini as different primary and secondary providers.")
    valid_agents = set(get_agent_ids())
    if not isinstance(enabled, list) or not enabled or len(enabled) > len(valid_agents):
        raise ValueError("At least one valid agent must remain enabled.")
    if any(not isinstance(agent, str) or agent not in valid_agents for agent in enabled):
        raise ValueError("Unknown agent in enabled_agents.")
    if len(enabled) != len(set(enabled)):
        raise ValueError("Agent selections must be unique.")
    if not isinstance(completed, bool):
        raise ValueError("setup_completed must be a boolean.")
    if not isinstance(use_feedback, bool):
        raise ValueError("use_feedback_personalization must be a boolean.")
    return {
        "display_name": name.strip(),
        "language": language,
        "response_style": style,
        "primary_provider": primary,
        "secondary_provider": secondary,
        "enabled_agents": sorted(enabled),
        "setup_completed": completed,
        "use_feedback_personalization": use_feedback,
    }

def get_profile() -> dict[str, Any]:
    with get_connection() as connection:
        row = connection.execute("SELECT value FROM system_state WHERE key=?", (PROFILE_KEY,)).fetchone()
    if not row:
        return dict(DEFAULT_PROFILE)
    try:
        stored = json.loads(row["value"])
        return validate_profile(stored)
    except (TypeError, ValueError, json.JSONDecodeError):
        return dict(DEFAULT_PROFILE)

def save_profile(payload: dict[str, Any]) -> dict[str, Any]:
    profile = validate_profile(payload)
    encoded = json.dumps(profile, ensure_ascii=False, separators=(",", ":"))
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO system_state(key, value, updated_at)
               VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))
               ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            (PROFILE_KEY, encoded),
        )
    return profile
