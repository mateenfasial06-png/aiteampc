from __future__ import annotations

from datetime import datetime, timezone

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def test_command_center_snapshot_aggregates_local_state(tmp_path, monkeypatch):
    database = tmp_path / "command-center.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus", "falcon"], "setup_completed": True,
    })
    monkeypatch.setattr(main, "get_system_state", lambda: {
        "automation_enabled": False, "emergency_stop": True,
    })
    monkeypatch.setattr(main, "get_agents", lambda: [
        {"id": "maximus", "name": "MAXIMUS", "role": "Personal Assistant"},
        {"id": "falcon", "name": "FALCON", "role": "Chief Commander"},
        {"id": "blaze", "name": "BLAZE", "role": "PC Operator"},
    ])
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            "INSERT INTO tasks(id,title,agent_id,status,created_at,updated_at) VALUES(?,?,?,?,?,?)",
            ("task-1", "Prepare project brief", "maximus", "queued", now, now),
        )
        connection.execute(
            """INSERT INTO tool_approvals
               (id,agent_id,tool_name,summary,details_json,status,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            ("approval-1", "blaze", "browser", "Review visible page", "{}", "pending", now),
        )
        connection.execute(
            """INSERT INTO reminders
               (id,title,due_at,recurrence,status,last_notified_at,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("reminder-1", "Review plans", now, "none", "active", "", now, now),
        )
        connection.execute(
            """INSERT INTO audit_events
               (id,event_type,actor,target,outcome,metadata_json,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            ("event-1", "task_created", "local_user", "task-1", "success", "{}", now),
        )

    snapshot = main.command_center_snapshot()
    assert snapshot["connection"] == "local_api"
    assert snapshot["tasks"] == {"total": 1, "queued": 1, "completed": 0}
    assert snapshot["approvals"]["pending"] == 1
    assert snapshot["reminders"]["active"] == 1
    assert snapshot["safety"]["emergency_stop"] is True
    assert [agent["enabled"] for agent in snapshot["agents"]] == [True, True, False]
    assert [agent["status"] for agent in snapshot["agents"]] == ["queued", "idle", "disabled"]
    assert snapshot["agents"][0]["queued_work"] == 1
    assert snapshot["activity"][0]["event_type"] == "task_created"
