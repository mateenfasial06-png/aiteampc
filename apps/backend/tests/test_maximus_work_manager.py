from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def _work_manager_db(tmp_path, monkeypatch, *, enabled=True, emergency_stop=True):
    database = tmp_path / "maximus-work-manager.sqlite3"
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


def _insert_plan(database, plan_id, status, request):
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO agent_plans
               (id, request, provider, model, plan_json, status, created_at)
               VALUES (?, ?, 'groq', 'test-model', '[]', ?, ?)""",
            (plan_id, request, status, now),
        )
    return now


def _insert_run(database, run_id, plan_id, status, updated_at, recovery_state=""):
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO task_runs
               (id, plan_id, status, recovery_state, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (run_id, plan_id, status, recovery_state, now, updated_at),
        )
        connection.execute(
            """INSERT INTO run_steps
               (id, run_id, step_index, title, agent_id, objective, status,
                depends_on_step_id, created_at, updated_at)
               VALUES (?, ?, 0, 'Research step', 'ares', 'private objective',
                       'queued', NULL, ?, ?)""",
            (run_id + "-step", run_id, now, updated_at),
        )


def test_work_manager_separates_draft_approval_from_explicit_run_start(tmp_path, monkeypatch):
    database = _work_manager_db(tmp_path, monkeypatch, emergency_stop=True)
    _insert_plan(database, "draft-plan", "pending", "Private draft goal")
    _insert_plan(database, "approved-plan", "approved", "Approved plan goal")
    _insert_run(database, "queued-run", "approved-plan", "queued",
                datetime.now(timezone.utc).isoformat())

    result = main.maximus_work_manager()
    by_id = {item["id"]: item for item in result["items"]}

    assert result["mode"] == "read_only_approval_preserving_queue"
    assert result["emergency_stop"] is True
    assert by_id["plan-review:draft-plan"]["state"] == "needs_approval"
    assert by_id["plan-review:draft-plan"]["action_label"] == "Review plan"
    assert "plan-queue:approved-plan" not in by_id
    assert by_id["run:queued-run"]["state"] == "awaiting_explicit_start"
    assert by_id["run:queued-run"]["action_label"] == "Inspect queued run (Emergency Stop active)"
    assert "start" in result["notice"].lower()
    assert "private objective" not in str(result)
    with get_connection(database) as connection:
        saved = connection.execute("SELECT status FROM task_runs WHERE id='queued-run'").fetchone()
    assert saved["status"] == "queued"


def test_work_manager_flags_failed_interrupted_and_stale_runs_for_manual_review(tmp_path, monkeypatch):
    database = _work_manager_db(tmp_path, monkeypatch, emergency_stop=False)
    now = datetime.now(timezone.utc)
    _insert_plan(database, "failed-plan", "approved", "Failed run")
    _insert_plan(database, "stale-plan", "approved", "Stale run")
    _insert_run(database, "failed-run", "failed-plan", "failed", now.isoformat(), "interrupted")
    _insert_run(database, "stale-run", "stale-plan", "running",
                (now - timedelta(minutes=30)).isoformat())

    result = main.maximus_work_manager()
    by_id = {item["id"]: item for item in result["items"]}

    assert by_id["run:failed-run"]["state"] == "manual_recovery"
    assert by_id["run:stale-run"]["state"] == "possibly_stalled"
    assert by_id["run:failed-run"]["action_label"] == "Review recovery"


def test_work_manager_exposes_pending_action_approval_as_review_only(tmp_path, monkeypatch):
    database = _work_manager_db(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO tool_approvals
               (id, agent_id, tool_name, summary, details_json, status, created_at)
               VALUES ('approval-1', 'blaze', 'desktop', 'Confirm visible action',
                       '{}', 'pending', ?)""",
            (now,),
        )

    result = main.maximus_work_manager()
    approval = next(item for item in result["items"] if item["id"] == "approval:approval-1")

    assert approval["state"] == "needs_approval"
    assert approval["target"] == "security"
    assert approval["action_label"] == "Review approval"


def test_work_manager_requires_enabled_maximus(tmp_path, monkeypatch):
    _work_manager_db(tmp_path, monkeypatch, enabled=False)

    with pytest.raises(HTTPException) as error:
        main.maximus_work_manager()

    assert error.value.status_code == 403


def test_work_manager_includes_due_reminders_without_acknowledging_them(tmp_path, monkeypatch):
    database = _work_manager_db(tmp_path, monkeypatch)
    due_at = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO reminders
               (id, title, due_at, recurrence, status, last_notified_at, created_at, updated_at)
               VALUES ('reminder-1', 'Review project notes', ?, 'none', 'active', '', ?, ?)""",
            (due_at, now, now),
        )

    result = main.maximus_work_manager()
    reminder = next(item for item in result["items"] if item["id"] == "reminder:reminder-1")

    assert reminder["state"] == "due"
    assert reminder["action_label"] == "Review reminder"
    assert result["counts"]["due_reminders"] == 1
    with get_connection(database) as connection:
        saved = connection.execute("SELECT status, last_notified_at FROM reminders WHERE id='reminder-1'").fetchone()
    assert saved["status"] == "active"
    assert saved["last_notified_at"] == ""
