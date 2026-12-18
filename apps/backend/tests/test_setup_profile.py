from __future__ import annotations

import pytest

from apps.backend.app.setup_profile import DEFAULT_PROFILE, validate_profile


def test_default_setup_profile_has_nine_canonical_agents():
    profile = validate_profile(dict(DEFAULT_PROFILE))
    assert profile["language"] == "roman_urdu"
    assert profile["response_style"] == "concise_stepwise"
    assert profile["primary_provider"] == "groq"
    assert profile["secondary_provider"] == "gemini"
    assert len(profile["enabled_agents"]) == 9
    assert profile["setup_completed"] is False
    assert profile["use_feedback_personalization"] is True


def test_setup_profile_accepts_owner_preferences():
    payload = {
        **DEFAULT_PROFILE,
        "display_name": "Commander",
        "language": "english",
        "response_style": "balanced",
        "primary_provider": "gemini",
        "secondary_provider": "groq",
        "enabled_agents": ["maximus", "falcon"],
        "setup_completed": True,
    }
    profile = validate_profile(payload)
    assert profile["display_name"] == "Commander"
    assert profile["enabled_agents"] == ["falcon", "maximus"]
    assert profile["setup_completed"] is True


@pytest.mark.parametrize("change", [
    {"language": "unsupported"},
    {"response_style": "unbounded"},
    {"primary_provider": "groq", "secondary_provider": "groq"},
    {"enabled_agents": []},
    {"enabled_agents": ["unknown-agent"]},
    {"enabled_agents": ["maximus", "maximus"]},
    {"display_name": "x" * 81},
    {"unexpected": "field"},
    {"setup_completed": "yes"},
])
def test_setup_profile_rejects_invalid_values(change):
    with pytest.raises(ValueError):
        validate_profile({**DEFAULT_PROFILE, **change})


def test_setup_profile_can_disable_feedback_personalization():
    profile = validate_profile({**DEFAULT_PROFILE, "use_feedback_personalization": False})
    assert profile["use_feedback_personalization"] is False


def test_setup_profile_rejects_non_boolean_feedback_personalization():
    with pytest.raises(ValueError, match="use_feedback_personalization"):
        validate_profile({**DEFAULT_PROFILE, "use_feedback_personalization": "yes"})
