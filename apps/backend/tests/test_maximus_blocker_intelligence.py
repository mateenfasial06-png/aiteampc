from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def _setup(tmp_path, monkeypatch, *, enabled=True, emergency_stop=False):
    database = tmp_path / "maximus-blockers.sqlite3"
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


def _plan(database, plan_id):
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO agent_plans
               (id, request, provider, model, plan_json, status, created_at)
               VALUES (?, 'test objective', 'groq', 'test-model', '[]', 'approved', ?)""",
            (plan_id, now),
        )
    return now


def _run(database, run_id, plan_id, status, updated_at):
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO task_runs
               (id, plan_id, status, recovery_state, created_at, updated_at)
               VALUES (?, ?, ?, '', ?, ?)""",
            (run_id, plan_id, status, now, updated_at),
        )


def _step(database, step_id, run_id, index, status, *, dependency=None, error=""):
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO run_steps
               (id, run_id, step_index, title, agent_id, objective, status,
                depends_on_step_id, attempts, result, error, created_at, updated_at)
               VALUES (?, ?, ?, ?, 'ares', 'private objective', ?, ?, 1, '', ?, ?, ?)""",
            (step_id, run_id, index, "Step " + str(index), status, dependency, error, now, now),
        )


def test_blocker_intelligence_finds_dependency_and_failed_step_without_leaking_error(tmp_path, monkeypatch):
    database = _setup(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc).isoformat()
    _plan(database, "dependency-plan")
    _plan(database, "failed-plan")
    _run(database, "dependency-run", "dependency-plan", "running", now)
    _step(database, "dep-done", "dependency-run", 0, "completed")
    _step(database, "dep-blocked", "dependency-run", 1, "blocked", dependency="dep-done")
    _run(database, "failed-run", "failed-plan", "failed", now)
    _step(database, "failed-step", "failed-run", 0, "failed",
          error="401 unauthorized: API_KEY_SECRET_DO_NOT_LEAK")

    result = main.maximus_blocker_intelligence()
    reports = {item["run_id"]: item for item in result["reports"]}
    dependency = reports["dependency-run"]["blockers"][0]
    failed = reports["failed-run"]["blockers"][0]

    assert dependency["type"] == "blocked_dependency"
    assert dependency["dependency_state"] == "completed" or dependency["reason"]
    assert failed["type"] == "failed_step"
    assert failed["category"] == "provider_auth"
    assert "API_KEY_SECRET_DO_NOT_LEAK" not in str(result)
    assert "private objective" not in str(result)


def test_blocker_intelligence_flags_stale_worker_and_emergency_stop_without_mutation(tmp_path, monkeypatch):
    database = _setup(tmp_path, monkeypatch, emergency_stop=True)
    old = (datetime.now(timezone.utc) - timedelta(minutes=40)).isoformat()
    _plan(database, "stale-plan")
    _plan(database, "queued-plan")
    _run(database, "stale-run", "stale-plan", "running", old)
    _step(database, "stale-step", "stale-run", 0, "running")
    _run(database, "queued-run", "queued-plan", "queued", old)
    _step(database, "queued-step", "queued-run", 0, "queued")

    result = main.maximus_blocker_intelligence()
    reports = {item["run_id"]: item for item in result["reports"]}

    assert any(item["type"] == "stale_worker" for item in reports["stale-run"]["blockers"])
    assert any(item["type"] == "emergency_stop" for item in reports["queued-run"]["blockers"])
    assert result["emergency_stop"] is True
    with get_connection(database) as connection:
        queued = connection.execute("SELECT status FROM task_runs WHERE id='queued-run'").fetchone()
        step = connection.execute("SELECT status FROM run_steps WHERE id='queued-step'").fetchone()
    assert queued["status"] == "queued"
    assert step["status"] == "queued"


def test_blocker_intelligence_requires_enabled_maximus(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, enabled=False)
    with pytest.raises(HTTPException) as error:
        main.maximus_blocker_intelligence()
    assert error.value.status_code == 403
