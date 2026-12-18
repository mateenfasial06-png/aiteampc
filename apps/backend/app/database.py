from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from .config import DATABASE_PATH

SCHEMA_VERSION = 21


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def initialize_database(path: Path = DATABASE_PATH) -> None:
    """Create the current schema and apply ordered, repeatable schema migrations."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 200),
                agent_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK(status IN ('queued', 'completed')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 2000),
                category TEXT NOT NULL CHECK(category IN ('preference', 'project', 'goal', 'fact')),
                agent_id TEXT NOT NULL DEFAULT 'all',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS tool_approvals (
                id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                summary TEXT NOT NULL CHECK(length(summary) BETWEEN 1 AND 240),
                details_json TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'approved', 'rejected')),
                created_at TEXT NOT NULL,
                decided_at TEXT
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS system_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )

        applied = {
            row["version"]
            for row in connection.execute("SELECT version FROM schema_migrations")
        }
        if 1 not in applied:
            # Migration 1: durable, append-only local audit history.
            connection.execute(
                """CREATE TABLE IF NOT EXISTS audit_events (
                    id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL CHECK(length(event_type) BETWEEN 1 AND 80),
                    actor TEXT NOT NULL DEFAULT 'system',
                    target TEXT NOT NULL DEFAULT '',
                    outcome TEXT NOT NULL CHECK(outcome IN ('success', 'denied', 'failure')),
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_events_created_at ON audit_events(created_at DESC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_events_type ON audit_events(event_type)"
            )
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (1, _utc_now()),
            )
        if 2 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS workspace_changes (
                    id TEXT PRIMARY KEY,
                    relative_path TEXT NOT NULL,
                    old_content TEXT NOT NULL,
                    new_content TEXT NOT NULL,
                    old_hash TEXT NOT NULL,
                    new_hash TEXT NOT NULL,
                    diff TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected','applied','stale')),
                    created_at TEXT NOT NULL,
                    decided_at TEXT,
                    backup_id TEXT
                )"""
            )
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (2, _utc_now()),
            )
        if 3 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS terminal_commands (
                    id TEXT PRIMARY KEY,
                    command_key TEXT NOT NULL,
                    argv_json TEXT NOT NULL,
                    workspace_path TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected','completed','failed','timed_out','cancelled','output_limited')),
                    created_at TEXT NOT NULL,
                    decided_at TEXT,
                    finished_at TEXT,
                    exit_code INTEGER
                )"""
            )
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (3, _utc_now()),
            )
        if 4 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS agent_plans (
                    id TEXT PRIMARY KEY,
                    request TEXT NOT NULL CHECK(length(request) BETWEEN 1 AND 4000),
                    provider TEXT NOT NULL CHECK(provider IN ('groq','gemini')),
                    model TEXT NOT NULL,
                    plan_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected')),
                    created_at TEXT NOT NULL,
                    decided_at TEXT
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_agent_plans_created_at ON agent_plans(created_at DESC)"
            )
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (4, _utc_now()),
            )
        if 5 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    provider TEXT NOT NULL CHECK(provider IN ('groq','gemini')),
                    model TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS conversation_messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                    content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 12000),
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_conversation_messages_history ON conversation_messages(conversation_id, created_at)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_conversations_updated ON conversations(updated_at DESC)"
            )
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (5, _utc_now()),
            )
        if 6 not in applied:
            connection.execute("""CREATE TABLE IF NOT EXISTS task_runs (
                id TEXT PRIMARY KEY, plan_id TEXT NOT NULL UNIQUE REFERENCES agent_plans(id),
                status TEXT NOT NULL CHECK(status IN ('queued','running','completed','failed','cancelled')),
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL, started_at TEXT, finished_at TEXT
            )""")
            connection.execute("""CREATE TABLE IF NOT EXISTS run_steps (
                id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES task_runs(id) ON DELETE CASCADE,
                step_index INTEGER NOT NULL CHECK(step_index >= 0), title TEXT NOT NULL,
                agent_id TEXT NOT NULL, objective TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('queued','blocked','running','completed','failed','cancelled')),
                depends_on_step_id TEXT REFERENCES run_steps(id),
                attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 3),
                result TEXT NOT NULL DEFAULT '', error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(run_id, step_index)
            )""")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_run_steps_queue ON run_steps(status, created_at)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_task_runs_created ON task_runs(created_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (6, _utc_now()))
        if 7 not in applied:
            connection.execute("ALTER TABLE agent_plans ADD COLUMN provider_slot INTEGER NOT NULL DEFAULT 1 CHECK(provider_slot BETWEEN 1 AND 4)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (7, _utc_now()))
        if 8 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS browser_workflows (
                    id TEXT PRIMARY KEY CHECK(id = 'default'),
                    steps_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                "INSERT INTO browser_workflows(id, steps_json, updated_at) VALUES ('default', '[]', ?)",
                (_utc_now(),),
            )
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (8, _utc_now()))
        if 9 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS browser_workflow_events (
                    id TEXT PRIMARY KEY,
                    step_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    event_type TEXT NOT NULL CHECK(event_type IN ('queued','clicked','blocked','cleared')),
                    detail TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_browser_workflow_events_created ON browser_workflow_events(created_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (9, _utc_now()))
        if 10 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS memory_entries (
                    id TEXT PRIMARY KEY,
                    scope TEXT NOT NULL CHECK(scope IN ('user','agent_private','team_shared','project','knowledge')),
                    owner_agent_id TEXT NOT NULL DEFAULT '',
                    project_id TEXT NOT NULL DEFAULT '',
                    content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 12000),
                    category TEXT NOT NULL DEFAULT 'fact',
                    source_type TEXT NOT NULL DEFAULT 'user',
                    source_ref TEXT NOT NULL DEFAULT '',
                    version INTEGER NOT NULL DEFAULT 1 CHECK(version >= 1),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_memory_entries_scope_owner ON memory_entries(scope, owner_agent_id, project_id, updated_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (10, _utc_now()))
        if 11 not in applied:
            connection.execute("ALTER TABLE task_runs ADD COLUMN review_json TEXT NOT NULL DEFAULT '{}'")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (11, _utc_now()))
        if 12 not in applied:
            connection.execute("ALTER TABLE task_runs ADD COLUMN recovery_state TEXT NOT NULL DEFAULT '' CHECK(recovery_state IN ('', 'interrupted'))")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (12, _utc_now()))
        if 13 not in applied:
            connection.execute("ALTER TABLE task_runs ADD COLUMN review_attempts INTEGER NOT NULL DEFAULT 0 CHECK(review_attempts BETWEEN 0 AND 1)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (13, _utc_now()))
        if 14 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 120),
                    description TEXT NOT NULL DEFAULT '' CHECK(length(description) <= 2000),
                    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','archived')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS project_agent_assignments (
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    agent_id TEXT NOT NULL,
                    assigned_at TEXT NOT NULL,
                    PRIMARY KEY(project_id, agent_id)
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_project_assignments_agent ON project_agent_assignments(agent_id, project_id)")
            connection.execute("ALTER TABLE agent_plans ADD COLUMN project_id TEXT NOT NULL DEFAULT ''")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_agent_plans_project ON agent_plans(project_id, created_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (14, _utc_now()))
        if 15 not in applied:
            # Preserve existing user-created notes when the dashboard moves to scoped memory.
            connection.execute(
                """INSERT OR IGNORE INTO memory_entries
                   (id, scope, owner_agent_id, project_id, content, category, source_type,
                    source_ref, version, created_at, updated_at)
                   SELECT id,
                          CASE
                            WHEN agent_id IN ('maximus','falcon') THEN 'user'
                            WHEN agent_id='all' THEN 'team_shared'
                            ELSE 'agent_private'
                          END,
                          CASE WHEN agent_id NOT IN ('all','maximus','falcon') THEN agent_id ELSE '' END,
                          '',
                          content,
                          CASE
                            WHEN category='preference' THEN 'user'
                            WHEN category='goal' THEN 'user'
                            WHEN category='project' THEN 'project'
                            ELSE category
                          END,
                          'legacy_memory',
                          'memories:' || id,
                          1, created_at, updated_at
                   FROM memories"""
            )
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (15, _utc_now()))
        if 16 not in applied:
            connection.execute("ALTER TABLE projects ADD COLUMN workspace_path TEXT")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (16, _utc_now()))
        if 17 not in applied:
            connection.execute("ALTER TABLE memory_entries ADD COLUMN confidence REAL CHECK(confidence IS NULL OR (confidence >= 0 AND confidence <= 1))")
            connection.execute("ALTER TABLE memory_entries ADD COLUMN expires_at TEXT")
            connection.execute("ALTER TABLE memory_entries ADD COLUMN sensitivity TEXT NOT NULL DEFAULT 'normal' CHECK(sensitivity IN ('normal','personal','restricted'))")
            connection.execute("""CREATE TABLE IF NOT EXISTS memory_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                memory_id TEXT NOT NULL REFERENCES memory_entries(id) ON DELETE CASCADE,
                version INTEGER NOT NULL CHECK(version >= 1),
                scope TEXT NOT NULL, owner_agent_id TEXT NOT NULL DEFAULT '',
                project_id TEXT NOT NULL DEFAULT '', content TEXT NOT NULL,
                category TEXT NOT NULL, source_type TEXT NOT NULL, source_ref TEXT NOT NULL DEFAULT '',
                confidence REAL, expires_at TEXT, sensitivity TEXT NOT NULL DEFAULT 'normal',
                created_at TEXT NOT NULL, UNIQUE(memory_id, version)
            )""")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_memory_versions_memory ON memory_versions(memory_id, version DESC)")
            connection.execute("""INSERT OR IGNORE INTO memory_versions
                (memory_id, version, scope, owner_agent_id, project_id, content, category,
                 source_type, source_ref, confidence, expires_at, sensitivity, created_at)
                SELECT id, version, scope, owner_agent_id, project_id, content, category,
                       source_type, source_ref, NULL, NULL, 'normal', updated_at FROM memory_entries""")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (17, _utc_now()))
        if 18 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS reminders (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 180),
                    due_at TEXT NOT NULL,
                    recurrence TEXT NOT NULL DEFAULT 'none' CHECK(recurrence IN ('none','daily','weekly')),
                    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','completed')),
                    last_notified_at TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_reminders_due_status ON reminders(status, due_at)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (18, _utc_now()))
        if 19 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS notification_states (
                    notification_id TEXT PRIMARY KEY CHECK(length(notification_id) BETWEEN 1 AND 300),
                    state TEXT NOT NULL DEFAULT 'unread' CHECK(state IN ('unread','read','dismissed')),
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_notification_states_state ON notification_states(state, updated_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (19, _utc_now()))
        if 20 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS agent_messages (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES task_runs(id) ON DELETE CASCADE,
                    step_id TEXT NOT NULL REFERENCES run_steps(id) ON DELETE CASCADE,
                    sender_agent_id TEXT NOT NULL,
                    recipient_agent_id TEXT NOT NULL,
                    message_type TEXT NOT NULL CHECK(message_type IN ('handoff','delegation')),
                    payload_json TEXT NOT NULL CHECK(length(payload_json) BETWEEN 2 AND 12000),
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_agent_messages_run_created ON agent_messages(run_id, created_at, id)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (20, _utc_now()))
        if 21 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS maximus_briefings (
                    run_id TEXT PRIMARY KEY REFERENCES task_runs(id) ON DELETE CASCADE,
                    provider TEXT NOT NULL CHECK(provider IN ('groq','gemini')),
                    model TEXT NOT NULL CHECK(length(model) BETWEEN 2 AND 100),
                    content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 12000),
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (21, _utc_now()))
        connection.commit()


def record_audit_event(
    event_type: str,
    *,
    actor: str = "system",
    target: str = "",
    outcome: str = "success",
    metadata: dict | None = None,
    path: Path = DATABASE_PATH,
) -> str:
    """Persist a small local audit event; callers must never pass credentials or secrets."""
    if not event_type or len(event_type) > 80:
        raise ValueError("event_type must contain 1-80 characters.")
    if outcome not in {"success", "denied", "failure"}:
        raise ValueError("Invalid audit outcome.")
    safe_metadata = metadata or {}
    encoded = json.dumps(safe_metadata, ensure_ascii=False, separators=(",", ":"))
    if len(encoded) > 4000:
        raise ValueError("Audit metadata exceeds 4000 characters.")
    event_id = str(uuid4())
    with get_connection(path) as connection:
        connection.execute(
            """INSERT INTO audit_events
               (id, event_type, actor, target, outcome, metadata_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (event_id, event_type, actor[:80], target[:240], outcome, encoded, _utc_now()),
        )
    return event_id


@contextmanager
def get_connection(path: Path = DATABASE_PATH) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
