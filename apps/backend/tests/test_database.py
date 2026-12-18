from __future__ import annotations

import sqlite3

import pytest

from app.database import initialize_database, record_audit_event


def test_database_migrations_are_versioned_and_repeatable(tmp_path):
    database = tmp_path / "state" / "army.sqlite3"

    initialize_database(database)
    initialize_database(database)

    with sqlite3.connect(database) as connection:
        versions = connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall()
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert versions == [(1,), (2,), (3,), (4,), (5,), (6,), (7,), (8,), (9,), (10,), (11,), (12,), (13,), (14,), (15,), (16,), (17,)]
    assert {"tasks", "memories", "tool_approvals", "system_state", "audit_events", "workspace_changes", "terminal_commands", "agent_plans", "conversations", "conversation_messages", "task_runs", "run_steps", "browser_workflows", "browser_workflow_events", "memory_entries", "projects", "project_agent_assignments", "memory_versions"} <= tables


def test_audit_event_persists_structured_metadata(tmp_path):
    database = tmp_path / "army.sqlite3"
    initialize_database(database)

    event_id = record_audit_event(
        "workspace_change_reviewed",
        actor="local_user",
        target="sample-project",
        metadata={"files_changed": 2},
        path=database,
    )

    with sqlite3.connect(database) as connection:
        row = connection.execute(
            "SELECT event_type, actor, target, outcome, metadata_json FROM audit_events WHERE id=?",
            (event_id,),
        ).fetchone()

    assert row[0:4] == ("workspace_change_reviewed", "local_user", "sample-project", "success")
    assert row[4] == '{"files_changed":2}'


@pytest.mark.parametrize("outcome", ["pending", "approved!", ""])
def test_audit_event_rejects_invalid_outcome(tmp_path, outcome):
    database = tmp_path / "army.sqlite3"
    initialize_database(database)

    with pytest.raises(ValueError, match="Invalid audit outcome"):
        record_audit_event("test_event", outcome=outcome, path=database)


def test_audit_event_rejects_oversized_metadata(tmp_path):
    database = tmp_path / "army.sqlite3"
    initialize_database(database)

    with pytest.raises(ValueError, match="exceeds 4000"):
        record_audit_event("test_event", metadata={"payload": "x" * 5000}, path=database)


def test_browser_workflow_storage_is_initialized_and_persistent(tmp_path):
    database = tmp_path / "army.sqlite3"
    initialize_database(database)
    with sqlite3.connect(database) as connection:
        initial = connection.execute(
            "SELECT steps_json FROM browser_workflows WHERE id='default'"
        ).fetchone()
        connection.execute(
            "UPDATE browser_workflows SET steps_json=? WHERE id='default'",
            ('[{"id":"step-1","label":"Open menu","purpose":"Select the visible menu"}]',),
        )
        saved = connection.execute(
            "SELECT steps_json FROM browser_workflows WHERE id='default'"
        ).fetchone()
    assert initial == ("[]",)
    assert '"Open menu"' in saved[0]
    initialize_database(database)
    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT steps_json FROM browser_workflows WHERE id='default'"
        ).fetchone() == saved


def test_task_run_recovery_and_review_budgets_are_migrated(tmp_path):
    database = tmp_path / "army.sqlite3"
    initialize_database(database)
    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(task_runs)")}
    assert {"review_json", "recovery_state", "review_attempts"} <= columns



def test_project_plan_link_column_is_migrated(tmp_path):
    database = tmp_path / "army.sqlite3"
    initialize_database(database)
    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(agent_plans)")}
    assert "project_id" in columns



def test_legacy_memories_are_preserved_in_scoped_memory(tmp_path):
    database = tmp_path / "legacy.sqlite3"
    initialize_database(database)
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO memories(id,content,category,agent_id,created_at,updated_at) VALUES(?,?,?,?,?,?)",
            ("legacy-user", "Use concise Roman English.", "preference", "maximus", "2026-01-01", "2026-01-02"),
        )
        connection.execute(
            "INSERT INTO memories(id,content,category,agent_id,created_at,updated_at) VALUES(?,?,?,?,?,?)",
            ("legacy-team", "Use safe approval gates.", "fact", "all", "2026-01-01", "2026-01-02"),
        )
        connection.execute("DELETE FROM schema_migrations WHERE version=15")
    initialize_database(database)
    with sqlite3.connect(database) as connection:
        rows = connection.execute(
            "SELECT id,scope,owner_agent_id,category,source_type,source_ref FROM memory_entries WHERE id LIKE 'legacy-%' ORDER BY id"
        ).fetchall()
    assert rows == [
        ("legacy-team", "team_shared", "", "fact", "legacy_memory", "memories:legacy-team"),
        ("legacy-user", "user", "", "user", "legacy_memory", "memories:legacy-user"),
    ]
