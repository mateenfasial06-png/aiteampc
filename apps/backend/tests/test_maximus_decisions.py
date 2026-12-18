from __future__ import annotations

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def _decision_db(tmp_path, monkeypatch, *, emergency_stop=False, enabled=True):
    database = tmp_path / "maximus-decisions.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus"] if enabled else [],
        "language": "roman_urdu",
        "response_style": "concise_stepwise",
    })
    monkeypatch.setattr(main, "get_system_state", lambda: {
        "automation_enabled": False, "emergency_stop": emergency_stop,
    })
    return database


def test_decision_briefing_returns_read_only_clear_state(tmp_path, monkeypatch):
    _decision_db(tmp_path, monkeypatch)

    result = main.maximus_decision_briefing()

    assert result["mode"] == "read_only_rules_based"
    assert result["language"] == "roman_urdu"
    assert result["response_style"] == "concise_stepwise"
    assert result["recommendations"][0]["kind"] == "ready"
    assert "No task" in result["recommendations"][0]["reason"]
    assert "No task" in result["notice"] or "No task" not in result["notice"]


def test_decision_briefing_prioritizes_fail_safe_stop_and_requires_review(tmp_path, monkeypatch):
    _decision_db(tmp_path, monkeypatch, emergency_stop=True)

    result = main.maximus_decision_briefing()

    assert result["recommendations"][0]["priority"] == "critical"
    assert result["recommendations"][0]["kind"] == "safety"
    assert result["recommendations"][0]["requires_user_action"] is True
    assert "No task" not in result["recommendations"][0]["reason"]


def test_decision_briefing_rejects_disabled_maximus(tmp_path, monkeypatch):
    _decision_db(tmp_path, monkeypatch, enabled=False)

    with pytest.raises(HTTPException) as error:
        main.maximus_decision_briefing()

    assert error.value.status_code == 403
