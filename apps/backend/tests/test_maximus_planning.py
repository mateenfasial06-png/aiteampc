from __future__ import annotations

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database
from apps.backend.app.schemas import MaximusPlanCreate


def _planning_db(tmp_path, monkeypatch, *, enabled=True, configured=True):
    database = tmp_path / "maximus-planning.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus", "falcon", "ares"] if enabled else ["falcon", "ares"],
        "primary_provider": "groq",
        "language": "roman_urdu",
        "response_style": "concise_stepwise",
    })
    monkeypatch.setattr(main, "provider_status", lambda provider: {
        "provider": provider, "configured": 1 if configured else 0,
        "slots": {"1": configured, "2": False, "3": False, "4": False},
    })
    return database


def test_maximus_creates_pending_plan_with_saved_provider_without_starting_run(tmp_path, monkeypatch):
    database = _planning_db(tmp_path, monkeypatch)
    monkeypatch.setattr(main, "generate_plan", lambda provider, slot, model, request, project_id: [
        {"title": "Research options", "agent_id": "ares", "objective": "Prepare a sourced summary."}
    ])

    result = main.create_maximus_plan(MaximusPlanCreate(request="Research a market opportunity"))

    assert result.status == "pending"
    assert result.provider == "groq"
    assert result.model == "llama-3.3-70b-versatile"
    assert result.plan[0].agent_id == "ares"
    with get_connection(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM agent_plans").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM task_runs").fetchone()[0] == 0


def test_maximus_planning_requires_enabled_agent_and_configured_provider(tmp_path, monkeypatch):
    _planning_db(tmp_path, monkeypatch, enabled=False)
    with pytest.raises(HTTPException) as disabled:
        main.create_maximus_plan(MaximusPlanCreate(request="Make a plan"))
    assert disabled.value.status_code == 403

    _planning_db(tmp_path, monkeypatch, enabled=True, configured=False)
    with pytest.raises(HTTPException) as missing_key:
        main.create_maximus_plan(MaximusPlanCreate(request="Make a plan"))
    assert missing_key.value.status_code == 409


def test_maximus_planning_rejects_credential_like_requests(tmp_path, monkeypatch):
    _planning_db(tmp_path, monkeypatch)
    with pytest.raises(HTTPException) as error:
        main.create_maximus_plan(MaximusPlanCreate(request="Use this api_key: abc123"))
    assert error.value.status_code == 422
