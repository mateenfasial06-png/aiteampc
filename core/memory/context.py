"""Bounded retrieval helpers for trusted-scope memory context.

Retrieved text is always task context, never policy or executable instructions.
"""
from __future__ import annotations

import sqlite3

MAX_CONTEXT_RECORDS = 12
MAX_CONTEXT_CHARS = 4000
MAX_RECORD_CHARS = 600


def _format_context(agent_id: str, allowed_scopes: set[str], project_id: str = "") -> str:
    try:
        from .store import MemoryStore
        assigned = {project_id} if project_id else set()
        records = MemoryStore().list_for_agent(agent_id, assigned_project_ids=assigned, limit=100, include_expired=False)
    except (OSError, RuntimeError, ValueError, sqlite3.Error):
        return ""

    lines: list[str] = []
    used = 0
    for record in records:
        if record.get("scope") not in allowed_scopes:
            continue
        if record.get("scope") == "project" and record.get("project_id") != project_id:
            continue
        if record.get("sensitivity", "normal") == "restricted":
            continue
        if record.get("sensitivity", "normal") == "personal" and agent_id not in {"user", "maximus", "falcon"}:
            continue
        content = str(record.get("content") or "").strip()
        if not content:
            continue
        line = (
            f"- [{record.get('scope')} | {record.get('category')} | "
            f"{record.get('source_type')}] {content[:MAX_RECORD_CHARS]}"
        )
        remaining = MAX_CONTEXT_CHARS - used
        if remaining <= 0 or len(lines) >= MAX_CONTEXT_RECORDS:
            break
        line = line[:remaining]
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines)


def maximus_memory_context() -> str:
    """MAXIMUS receives owner, own-private, team-shared and knowledge memory only."""
    return _format_context("maximus", {"user", "agent_private", "team_shared", "knowledge"})


def planning_memory_context() -> str:
    """FALCON may use user-approved user memory plus team and knowledge records."""
    return _format_context("falcon", {"user", "team_shared", "knowledge"})


def planning_project_memory_context(project_id: str) -> str:
    """FALCON may inspect project memory only for a user-selected existing project."""
    if not project_id:
        return ""
    try:
        from core.projects.store import ProjectStore
        ProjectStore().get(project_id)
    except (KeyError, OSError, RuntimeError, ValueError, sqlite3.Error):
        return ""
    return _format_context("user", {"project"}, project_id=project_id)


def specialist_memory_context(agent_id: str, project_id: str = "") -> str:
    """Specialists receive project memory only when explicitly assigned to that project."""
    allowed = {"agent_private", "team_shared", "knowledge"}
    if project_id:
        try:
            from core.projects.store import ProjectStore
            if project_id in ProjectStore().assigned_project_ids(agent_id):
                allowed.add("project")
            else:
                project_id = ""
        except (OSError, RuntimeError, ValueError, sqlite3.Error):
            project_id = ""
    return _format_context(agent_id, allowed, project_id=project_id)
