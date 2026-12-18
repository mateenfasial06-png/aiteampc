from __future__ import annotations

from datetime import datetime, timezone

import pytest

from apps.backend.app import main, run_engine
from apps.backend.app.database import get_connection, initialize_database


def _setup(tmp_path, monkeypatch, *, enabled=True):
    database = tmp_path / "maximus-recovery-advisor.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(run_engine, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus"] if enabled else [],
        "language": "roman_urdu",
        "response_style": "concise_stepwise",
    })
    monkeypatch.setattr(run_engine, "_emergency_stop_latched", False)
    return database


def _create_interrupted_run(database, *, approved=True, review_attempts=0, step_status="queued"):
    now = datetime.now(timezone.utc).isoformat()
    plan_id, run_id, step_id = "recovery-plan", "recovery-run", "recovery-step"
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO agent_plans
               (id, request, provider, model, plan_json, status, created_at, project_id)
               VALUES (?, 'Recovery test', 'groq', 'test-model', '[]', ?, ?, NULL)""",
            (plan_id, "approved" if approved else "rejected", now),
        )
        connection.execute(
            """INSERT INTO task_runs
               (id, plan_id, status, recovery_state, review_attempts, created_at, updated_at)
               VALUES (?, ?, 'failed', 'interrupted', ?, ?, ?)""",
            (run_id, plan_id, review_attempts, now, now),
        )
        connection.execute(
            """INSERT INTO run_steps
               (id, run_id, step_index, title, agent_id, objective, status,
                depends_on_step_id, attempts, result, error, created_at, updated_at)
               VALUES (?, ?, 0, 'First step', 'ares', 'private objective', ?,
                       NULL, 0, '', '', ?, ?)""",
            (step_id, run_id, step_status, now, now),
        )
    return run_id


def test_recovery_advisor_reports_explicit_resume_eligibility_without_starting_run(tmp_path, monkeypatch):
    database = _setup(tmp_path, monkeypatch)
    run_id = _create_interrupted_run(database)

    readiness = run_engine.inspect_resume_eligibility(run_id)
    report = main.maximus_recovery_advisor()["reports"][0]

    assert readiness["eligible"] is True
    assert report["eligible"] is True
    assert "explicit Resume" in report["next_step"]
    with get_connection(database) as connection:
        run = connection.execute("SELECT status, recovery_state FROM task_runs WHERE id=?", (run_id,)).fetchone()
    assert run["status"] == "failed"
    assert run["recovery_state"] == "interrupted"


@pytest.mark.parametrize("approved,review_attempts,step_status", [
    (False, 0, "queued"),
    (True, 1, "queued"),
    (True, 0, "running"),
])
def test_recovery_advisor_explains_persisted_resume_gates(tmp_path, monkeypatch, approved, review_attempts, step_status):
    database = _setup(tmp_path, monkeypatch)
    run_id = _create_interrupted_run(
        database, approved=approved, review_attempts=review_attempts, step_status=step_status,
    )

    result = run_engine.inspect_resume_eligibility(run_id)

    assert result["eligible"] is False
    assert result["reasons"]


def test_recovery_advisor_requires_enabled_maximus(tmp_path, monkeypatch):
    database = _setup(tmp_path, monkeypatch, enabled=False)
    _create_interrupted_run(database)

    with pytest.raises(Exception) as error:
        main.maximus_recovery_advisor()

    assert getattr(error.value, "status_code", None) == 403


def test_resume_eligibility_rejects_emergency_stop(tmp_path, monkeypatch):
    database = _setup(tmp_path, monkeypatch)
    run_id = _create_interrupted_run(database)
    monkeypatch.setattr(run_engine, "_emergency_stop_latched", True)

    result = run_engine.inspect_resume_eligibility(run_id)

    assert result["eligible"] is False
    assert any("Emergency Stop" in reason for reason in result["reasons"])
