from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def test_notifications_combine_local_events_without_private_payloads(tmp_path, monkeypatch):
    database = tmp_path / "notifications.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    now = datetime.now(timezone.utc)
    current = now.isoformat()
    past = (now - timedelta(hours=1)).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO tool_approvals
               (id,agent_id,tool_name,summary,details_json,status,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            ("approval-1", "blaze", "browser", "Review visible page", '{"secret":"must-not-leak"}', "pending", current),
        )
        connection.execute(
            """INSERT INTO agent_plans
               (id,request,provider,model,plan_json,status,created_at,decided_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("plan-1", "private prompt must not leak", "groq", "model", "[]", "approved", past, current),
        )
        connection.execute(
            """INSERT INTO task_runs
               (id,plan_id,status,created_at,updated_at,started_at,finished_at)
               VALUES(?,?,?,?,?,?,?)""",
            ("run-123456789", "plan-1", "failed", past, current, past, current),
        )
        connection.execute(
            """INSERT INTO tasks(id,title,agent_id,status,created_at,updated_at)
               VALUES(?,?,?,?,?,?)""",
            ("task-1", "Prepare weekly report", "maximus", "completed", past, current),
        )
        connection.execute(
            """INSERT INTO reminders
               (id,title,due_at,recurrence,status,last_notified_at,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("reminder-1", "Call supplier", past, "none", "active", "", past, past),
        )
        connection.execute(
            """INSERT INTO audit_events
               (id,event_type,actor,target,outcome,metadata_json,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            ("event-1", "browser_navigation_denied", "blaze", "private-url", "denied", '{"token":"must-not-leak"}', current),
        )

    result = main.list_notifications(limit=40)
    kinds = {item["kind"] for item in result["items"]}
    assert {"approval", "run_failed", "task_completed", "reminder_due", "security_event"} <= kinds
    assert result["total"] == len(result["items"])
    encoded = str(result)
    assert "must-not-leak" not in encoded
    assert "private prompt must not leak" not in encoded
    assert "private-url" not in encoded
    approval = next(item for item in result["items"] if item["kind"] == "approval")
    assert approval["action_view"] == "security"
    assert any(item["description"] == "Prepare weekly report" for item in result["items"])


def test_notifications_validate_limit(tmp_path, monkeypatch):
    database = tmp_path / "notifications-limit.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    with pytest.raises(HTTPException):
        main.list_notifications(limit=101)
