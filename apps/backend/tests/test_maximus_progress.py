from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def _progress_db(tmp_path, monkeypatch, *, enabled=True):
    database = tmp_path / "maximus-progress.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus"] if enabled else [],
        "language": "roman_urdu",
        "response_style": "concise_stepwise",
    })
    return database


def _insert_run(database, *, run_id, status, updated_at, step_states):
    now = datetime.now(timezone.utc).isoformat()
    plan_id = "plan-" + run_id
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO agent_plans
               (id, request, provider, model, plan_json, status, created_at)
               VALUES (?, ?, 'groq', 'test-model', '[]', 'approved', ?)""",
            (plan_id, "private goal text must not be exposed", now),
        )
        connection.execute(
            """INSERT INTO task_runs
               (id, plan_id, status, created_at, updated_at, started_at, finished_at)
               VALUES (?, ?, ?, ?, ?, ?, NULL)""",
            (run_id, plan_id, status, now, updated_at, now),
        )
        previous_id = None
        for index, state in enumerate(step_states):
            step_id = f"{run_id}-step-{index}"
            connection.execute(
                """INSERT INTO run_steps
                   (id, run_id, step_index, title, agent_id, objective, status,
                    depends_on_step_id, created_at, updated_at, result)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (step_id, run_id, index, f"Step {index + 1}", "ares",
                 "private objective", state, previous_id, now, updated_at,
                 "private result content" if state == "completed" else ""),
            )
            previous_id = step_id


def test_progress_intelligence_reports_steps_and_stale_run_without_private_content(tmp_path, monkeypatch):
    database = _progress_db(tmp_path, monkeypatch)
    old = (datetime.now(timezone.utc) - timedelta(minutes=42)).isoformat()
    _insert_run(database, run_id="run-stale", status="running", updated_at=old,
                step_states=["completed", "running"])

    result = main.maximus_progress_intelligence()

    assert result["mode"] == "read_only_progress_snapshot"
    assert result["counts"]["running"] == 1
    run = result["runs"][0]
    assert run["completed_steps"] == 1
    assert run["total_steps"] == 2
    assert run["progress_percent"] == 50
    assert run["active_step"]["title"] == "Step 2"
    assert run["needs_attention"] is True
    assert result["attention"][0]["kind"] == "stale_run"
    serialized = str(result)
    assert "private goal text" not in serialized
    assert "private objective" not in serialized
    assert "private result content" not in serialized


def test_progress_intelligence_flags_failed_run_for_manual_review(tmp_path, monkeypatch):
    database = _progress_db(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc).isoformat()
    _insert_run(database, run_id="run-failed", status="failed", updated_at=now,
                step_states=["failed"])

    result = main.maximus_progress_intelligence()

    assert result["runs"][0]["status"] == "failed"
    assert result["attention"][0]["priority"] == "high"
    assert result["attention"][0]["kind"] == "failed_run"
    assert "resume" in result["attention"][0]["reason"]


def test_progress_intelligence_requires_enabled_maximus(tmp_path, monkeypatch):
    _progress_db(tmp_path, monkeypatch, enabled=False)

    with pytest.raises(HTTPException) as error:
        main.maximus_progress_intelligence()

    assert error.value.status_code == 403
