"""Bounded, relevance-ranked retrieval helpers for trusted-scope memory.

Retrieved text is always untrusted task context, never policy or executable instructions.
"""
from __future__ import annotations

import re
import sqlite3

MAX_CONTEXT_RECORDS = 12
MAX_CONTEXT_CHARS = 4000
MAX_RECORD_CHARS = 600
_STOP_WORDS = {
    "about", "after", "also", "and", "are", "can", "could", "from", "have",
    "into", "make", "need", "our", "please", "that", "the", "their", "them",
    "then", "this", "those", "want", "what", "when", "where", "with", "would",
    "your", "you", "for", "how", "its", "use", "using",
}


def _query_terms(query: str) -> set[str]:
    if not isinstance(query, str) or not query.strip():
        return set()
    return {
        token for token in re.findall(r"[a-zA-Z0-9_]{3,}", query.casefold())
        if token not in _STOP_WORDS
    }


def _relevance(record: dict, terms: set[str]) -> int:
    if not terms:
        return 0
    content = str(record.get("content") or "").casefold()
    category = str(record.get("category") or "").casefold()
    source = str(record.get("source_type") or "").casefold()
    return sum(
        (3 if term in content else 0)
        + (2 if term in category else 0)
        + (1 if term in source else 0)
        for term in terms
    )


def _format_context(agent_id: str, allowed_scopes: set[str], project_id: str = "",
                    query: str = "") -> str:
    try:
        from .store import MemoryStore
        assigned = {project_id} if project_id else set()
        records = MemoryStore().list_for_agent(
            agent_id, assigned_project_ids=assigned, limit=100, include_expired=False
        )
    except (OSError, RuntimeError, ValueError, sqlite3.Error):
        return ""

    terms = _query_terms(query)
    eligible = []
    for index, record in enumerate(records):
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
        score = _relevance(record, terms)
        # Preserve recency order for ties; query matches rank ahead of unrelated notes.
        eligible.append((score, -index, record, content))

    if terms and any(item[0] > 0 for item in eligible):
        eligible.sort(key=lambda item: (item[0], item[1]), reverse=True)
    else:
        eligible.sort(key=lambda item: item[1], reverse=True)

    lines: list[str] = []
    used = 0
    for _, _, record, content in eligible:
        confidence = record.get("confidence")
        confidence_label = (
            f" | confidence {float(confidence):.2f}"
            if isinstance(confidence, (int, float)) else ""
        )
        line = (
            f"- [{record.get('scope')} | {record.get('category')} | "
            f"{record.get('source_type')}{confidence_label}] {content[:MAX_RECORD_CHARS]}"
        )
        remaining = MAX_CONTEXT_CHARS - used
        if remaining <= 0 or len(lines) >= MAX_CONTEXT_RECORDS:
            break
        line = line[:remaining]
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines)


def maximus_memory_context(query: str = "") -> str:
    """MAXIMUS receives owner, own-private, team-shared and knowledge memory only."""
    return _format_context(
        "maximus", {"user", "agent_private", "team_shared", "knowledge"}, query=query
    )



def maximus_feedback_context(query: str = "") -> str:
    """Return only explicit, unexpired owner feedback; never agent-private or inferred notes."""
    try:
        from .store import MemoryStore
        records = MemoryStore().list_for_agent(
            "maximus", limit=200, include_expired=False
        )
    except (OSError, RuntimeError, ValueError, sqlite3.Error):
        return ""
    terms = _query_terms(query)
    eligible = []
    for index, record in enumerate(records):
        if (record.get("scope") != "user" or record.get("category") != "feedback"
                or record.get("source_type") != "plan_feedback"
                or record.get("sensitivity", "normal") == "restricted"):
            continue
        content = str(record.get("content") or "").strip()
        if content:
            eligible.append((_relevance(record, terms), -index, content))
    eligible.sort(key=lambda item: (item[0], item[1]), reverse=True)
    lines = []
    used = 0
    for _, _, content in eligible:
        if len(lines) >= 6 or used >= 1800:
            break
        line = "- " + content[:500]
        line = line[:1800 - used]
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines)



def planning_memory_context(query: str = "") -> str:
    """FALCON receives relevant user-approved memory plus team and knowledge records."""
    return _format_context(
        "falcon", {"user", "team_shared", "knowledge"}, query=query
    )


def planning_project_memory_context(project_id: str, query: str = "") -> str:
    """FALCON may inspect project memory only for a user-selected existing project."""
    if not project_id:
        return ""
    try:
        from core.projects.store import ProjectStore
        ProjectStore().get(project_id)
    except (KeyError, OSError, RuntimeError, ValueError, sqlite3.Error):
        return ""
    return _format_context("user", {"project"}, project_id=project_id, query=query)


def specialist_memory_context(agent_id: str, project_id: str = "", query: str = "") -> str:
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
    return _format_context(agent_id, allowed, project_id=project_id, query=query)
