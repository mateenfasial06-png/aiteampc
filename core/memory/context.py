"""Bounded retrieval helpers for trusted-scope memory context.

Retrieved text is always task context, never policy or executable instructions.
"""
from __future__ import annotations

import sqlite3

MAX_CONTEXT_RECORDS = 12
MAX_CONTEXT_CHARS = 4000
MAX_RECORD_CHARS = 600


def _format_context(agent_id: str, allowed_scopes: set[str]) -> str:
    try:
        from .store import MemoryStore
        records = MemoryStore().list_for_agent(agent_id, limit=100)
    except (OSError, RuntimeError, ValueError, sqlite3.Error):
        return ""

    lines: list[str] = []
    used = 0
    for record in records:
        if record.get("scope") not in allowed_scopes:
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


def planning_memory_context() -> str:
    """FALCON may use user-approved user memory plus team and knowledge records."""
    return _format_context("falcon", {"user", "team_shared", "knowledge"})


def specialist_memory_context(agent_id: str) -> str:
    """Specialists receive only shared-team and source-aware knowledge memory."""
    return _format_context(agent_id, {"team_shared", "knowledge"})
