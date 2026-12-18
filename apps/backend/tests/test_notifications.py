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
    assert result["unread_count"] == len(result["items"])
    assert result["high_priority_unread"] == 2
    assert result["items"][0]["priority"] == "high"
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


def test_notification_read_unread_and_dismiss_are_persistent(tmp_path, monkeypatch):
    database = tmp_path / "notification-states.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "record_audit_event", lambda *args, **kwargs: None)
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO tasks(id,title,agent_id,status,created_at,updated_at)
               VALUES(?,?,?,?,?,?)""",
            ("task-state-1", "Finish roadmap", "maximus", "completed", now, now),
        )

    initial = main.list_notifications()
    assert initial["unread_count"] == 1
    assert initial["items"][0]["state"] == "unread"
    assert initial["items"][0]["priority"] == "low"

    marked = main.update_notification_state("task:task-state-1", {"state": "read"})
    assert marked["state"] == "read"
    after_read = main.list_notifications()
    assert after_read["unread_count"] == 0
    assert after_read["items"][0]["state"] == "read"

    main.update_notification_state("task:task-state-1", {"state": "unread"})
    assert main.list_notifications()["unread_count"] == 1

    dismissed = main.update_notification_state("task:task-state-1", {"state": "dismissed"})
    assert dismissed["state"] == "dismissed"
    assert main.list_notifications()["total"] == 0


def test_mark_all_notifications_read_and_reject_invalid_state(tmp_path, monkeypatch):
    database = tmp_path / "notification-read-all.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "record_audit_event", lambda *args, **kwargs: None)
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO tasks(id,title,agent_id,status,created_at,updated_at)
               VALUES(?,?,?,?,?,?)""",
            ("task-read-all-1", "Prepare invoice", "maximus", "completed", now, now),
        )
        connection.execute(
            """INSERT INTO audit_events
               (id,event_type,actor,target,outcome,metadata_json,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            ("audit-read-all-1", "emergency_stop_activated", "local_user", "system", "success", "{}", now),
        )

    before_read = main.list_notifications()
    assert before_read["high_priority_unread"] == 1
    result = main.mark_all_notifications_read()
    assert result["updated"] == 2
    snapshot = main.list_notifications()
    assert snapshot["unread_count"] == 0
    assert all(item["state"] == "read" for item in snapshot["items"])

    with pytest.raises(HTTPException):
        main.update_notification_state("task:task-read-all-1", {"state": "delete"})


def test_recurring_reminder_occurrences_receive_fresh_notification_identity(tmp_path, monkeypatch):
    database = tmp_path / "notification-reminder-occurrences.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "record_audit_event", lambda *args, **kwargs: None)
    first_due = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    second_due = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO reminders
               (id,title,due_at,recurrence,status,last_notified_at,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("repeat-1", "Daily check-in", first_due, "daily", "active", "", first_due, first_due),
        )

    first = next(item for item in main.list_notifications()["items"] if item["kind"] == "reminder_due")
    assert first["id"] == "reminder:repeat-1@" + first_due
    main.update_notification_state(first["id"], {"state": "dismissed"})

    with get_connection(database) as connection:
        connection.execute(
            "UPDATE reminders SET due_at=?,last_notified_at='',updated_at=? WHERE id=?",
            (second_due, second_due, "repeat-1"),
        )
    second = next(item for item in main.list_notifications()["items"] if item["kind"] == "reminder_due")
    assert second["id"] != first["id"]
    assert second["state"] == "unread"


def test_notification_state_rejects_stale_source_outside_feed_window(tmp_path, monkeypatch):
    database = tmp_path / "notification-stale-source.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "record_audit_event", lambda *args, **kwargs: None)
    old = (datetime.now(timezone.utc) - timedelta(days=9)).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO tasks(id,title,agent_id,status,created_at,updated_at)
               VALUES(?,?,?,?,?,?)""",
            ("old-task", "Old task", "maximus", "completed", old, old),
        )
    with pytest.raises(HTTPException) as error:
        main.update_notification_state("task:old-task", {"state": "read"})
    assert error.value.status_code == 404
