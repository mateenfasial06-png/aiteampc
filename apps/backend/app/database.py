from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from .config import DATABASE_PATH

SCHEMA_VERSION = 28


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
            connection.execute(
                """CREATE TABLE IF NOT EXISTS agent_tool_requests (
                    id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    action TEXT NOT NULL,
                    summary TEXT NOT NULL CHECK(length(summary) BETWEEN 1 AND 240),
                    arguments_json TEXT NOT NULL DEFAULT '{}',
                    task_id TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending','approved','rejected')),
                    execution_status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(execution_status IN ('pending','executing','executed','failed')),
                    result_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    decided_at TEXT,
                    executed_at TEXT
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_agent_tool_requests_status ON agent_tool_requests(status, execution_status, created_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (11, _utc_now()))
        if 12 not in applied:
            connection.execute("ALTER TABLE run_steps ADD COLUMN tool_results_json TEXT NOT NULL DEFAULT '[]'")
            connection.execute("ALTER TABLE agent_tool_requests ADD COLUMN source_step_id TEXT NOT NULL DEFAULT ''")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_agent_tool_requests_source_step ON agent_tool_requests(source_step_id, created_at)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (12, _utc_now()))
        if 13 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS run_handoffs (
                    run_id TEXT PRIMARY KEY REFERENCES task_runs(id) ON DELETE CASCADE,
                    source_step_id TEXT NOT NULL REFERENCES run_steps(id) ON DELETE CASCADE,
                    status TEXT NOT NULL CHECK(status IN ('waiting','ready','resumed','cancelled')),
                    request_count INTEGER NOT NULL DEFAULT 0 CHECK(request_count BETWEEN 1 AND 5),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    resumed_at TEXT
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_run_handoffs_status ON run_handoffs(status, updated_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (13, _utc_now()))
        if 14 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS scheduled_jobs (
                    id TEXT PRIMARY KEY,
                    task_text TEXT NOT NULL CHECK(length(task_text) BETWEEN 1 AND 4000),
                    run_at TEXT NOT NULL,
                    timezone_name TEXT NOT NULL,
                    recurrence TEXT NOT NULL DEFAULT 'once'
                        CHECK(recurrence IN ('once','daily','weekly')),
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending','approved','paused','awaiting_confirmation','plan_created','cancelled','completed')),
                    provider TEXT NOT NULL CHECK(provider IN ('groq','gemini')),
                    provider_slot INTEGER NOT NULL DEFAULT 1 CHECK(provider_slot BETWEEN 1 AND 4),
                    model TEXT NOT NULL,
                    plan_id TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_triggered_at TEXT
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_scheduled_jobs_due ON scheduled_jobs(status, run_at)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (14, _utc_now()))
        if 15 not in applied:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(run_steps)").fetchall()}
            if "skill_ids_json" not in columns:
                connection.execute("ALTER TABLE run_steps ADD COLUMN skill_ids_json TEXT NOT NULL DEFAULT '[]'")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (15, _utc_now()))
        if 16 not in applied:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(memory_entries)").fetchall()}
            if "archived_at" not in columns:
                connection.execute("ALTER TABLE memory_entries ADD COLUMN archived_at TEXT")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_memory_entries_archived ON memory_entries(archived_at, updated_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (16, _utc_now()))
        if 17 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS knowledge_records (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 240),
                    content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 100000),
                    source_uri TEXT NOT NULL DEFAULT '',
                    source_type TEXT NOT NULL DEFAULT 'user',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    version INTEGER NOT NULL DEFAULT 1 CHECK(version >= 1),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    archived_at TEXT
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_records_updated ON knowledge_records(archived_at, updated_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (17, _utc_now()))
        if 18 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 120),
                    description TEXT NOT NULL DEFAULT '',
                    root_path TEXT NOT NULL,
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
            connection.execute("CREATE INDEX IF NOT EXISTS idx_project_agent_assignments_agent ON project_agent_assignments(agent_id, project_id)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (18, _utc_now()))
        if 19 not in applied:
            plan_columns = {row["name"] for row in connection.execute("PRAGMA table_info(agent_plans)").fetchall()}
            if "project_id" not in plan_columns:
                connection.execute("ALTER TABLE agent_plans ADD COLUMN project_id TEXT NOT NULL DEFAULT ''")
            step_columns = {row["name"] for row in connection.execute("PRAGMA table_info(run_steps)").fetchall()}
            if "project_id" not in step_columns:
                connection.execute("ALTER TABLE run_steps ADD COLUMN project_id TEXT NOT NULL DEFAULT ''")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (19, _utc_now()))
        if 20 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS skill_package_state (
                    skill_id TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
                    updated_at TEXT NOT NULL,
                    updated_by TEXT NOT NULL DEFAULT 'local_user'
                )"""
            )
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (20, _utc_now()))
        if 21 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS paper_portfolios (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 120),
                    base_currency TEXT NOT NULL CHECK(length(base_currency)=3),
                    initial_cash TEXT NOT NULL,
                    cash_balance TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS paper_trades (
                    id TEXT PRIMARY KEY,
                    portfolio_id TEXT NOT NULL REFERENCES paper_portfolios(id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL CHECK(length(symbol) BETWEEN 1 AND 32),
                    side TEXT NOT NULL CHECK(side IN ('buy','sell')),
                    quantity TEXT NOT NULL,
                    price TEXT NOT NULL,
                    fee TEXT NOT NULL DEFAULT '0',
                    trade_currency TEXT NOT NULL CHECK(length(trade_currency)=3),
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_paper_trades_portfolio ON paper_trades(portfolio_id, created_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (21, _utc_now()))
        if 22 not in applied:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(memory_entries)").fetchall()}
            if "confidence" not in columns:
                connection.execute("ALTER TABLE memory_entries ADD COLUMN confidence REAL NOT NULL DEFAULT 1.0")
            if "sensitivity" not in columns:
                connection.execute("ALTER TABLE memory_entries ADD COLUMN sensitivity TEXT NOT NULL DEFAULT 'normal'")
            if "expires_at" not in columns:
                connection.execute("ALTER TABLE memory_entries ADD COLUMN expires_at TEXT")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_memory_entries_expiry ON memory_entries(expires_at)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (22, _utc_now()))
        if 23 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS paper_marks (
                    portfolio_id TEXT NOT NULL REFERENCES paper_portfolios(id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL,
                    mark_price TEXT NOT NULL,
                    trade_currency TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(portfolio_id, symbol)
                )"""
            )
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (23, _utc_now()))
        if 24 not in applied:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(task_runs)").fetchall()}
            if "review_status" not in columns:
                connection.execute("ALTER TABLE task_runs ADD COLUMN review_status TEXT NOT NULL DEFAULT 'not_started'")
            if "review_json" not in columns:
                connection.execute("ALTER TABLE task_runs ADD COLUMN review_json TEXT NOT NULL DEFAULT '{}'")
            if "reviewed_at" not in columns:
                connection.execute("ALTER TABLE task_runs ADD COLUMN reviewed_at TEXT")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (24, _utc_now()))
        if 25 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS skill_package_versions (
                    skill_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    package_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    created_by TEXT NOT NULL DEFAULT 'system',
                    PRIMARY KEY(skill_id, version)
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS skill_package_version_state (
                    skill_id TEXT PRIMARY KEY,
                    active_version TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    updated_by TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_skill_package_versions_created ON skill_package_versions(skill_id, created_at DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (25, _utc_now()))
        if 26 not in applied:
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(run_steps)").fetchall()}
            if "result_json" not in columns:
                connection.execute("ALTER TABLE run_steps ADD COLUMN result_json TEXT NOT NULL DEFAULT '{}'")
            if "output_validation_status" not in columns:
                connection.execute("ALTER TABLE run_steps ADD COLUMN output_validation_status TEXT NOT NULL DEFAULT 'not_applicable'")
            if "output_validation_errors_json" not in columns:
                connection.execute("ALTER TABLE run_steps ADD COLUMN output_validation_errors_json TEXT NOT NULL DEFAULT '[]'")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (26, _utc_now()))
        if 27 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS memory_entry_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    memory_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    snapshot_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    created_by TEXT NOT NULL,
                    change_type TEXT NOT NULL,
                    UNIQUE(memory_id, version)
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_memory_entry_versions_memory ON memory_entry_versions(memory_id, version DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (27, _utc_now()))
        if 28 not in applied:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS knowledge_record_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    snapshot_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    change_type TEXT NOT NULL,
                    UNIQUE(record_id, version)
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_versions_record ON knowledge_record_versions(record_id, version DESC)")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (28, _utc_now()))
        connection.commit()


def _redact_audit_value(value):
    sensitive = ("api_key", "password", "secret", "token", "otp", "cookie", "private_key", "authorization")
    if isinstance(value, dict):
        return {
            str(key): ("[REDACTED]" if any(term in str(key).casefold() for term in sensitive)
                       else _redact_audit_value(item))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact_audit_value(item) for item in value[:100]]
    if isinstance(value, str):
        import re
        cleaned = value[:2000]
        patterns = (
            r"(?i)(api[_ -]?key|password|secret|access[_ -]?token|refresh[_ -]?token|otp)\s*[:=]\s*[^\s,;]+",
            r"(?i)bearer\s+[A-Za-z0-9._~+/-]+=*",
        )
        for pattern in patterns:
            cleaned = re.sub(pattern, lambda match: match.group(1) + "=[REDACTED]" if match.lastindex else "Bearer [REDACTED]", cleaned)
        return cleaned
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)[:500]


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
    safe_metadata = _redact_audit_value(metadata or {})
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
