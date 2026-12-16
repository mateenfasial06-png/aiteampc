"""Stable contracts shared by agents, tools, runtime and the API."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class TaskEnvelope:
    task_id: str
    objective: str
    agent_id: str = "maximus"
    project_id: str | None = None
    priority: int = 5
    context: dict[str, Any] = field(default_factory=dict)
    constraints: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class ToolRequest:
    tool_name: str
    action: str
    arguments: dict[str, Any] = field(default_factory=dict)
    agent_id: str = "maximus"
    task_id: str | None = None
    approval_id: str | None = None


@dataclass(slots=True)
class ToolResult:
    ok: bool
    tool_name: str
    action: str
    output: Any = None
    error: str = ""
    started_at: str = field(default_factory=utc_now)
    finished_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class PermissionDecision:
    allowed: bool
    requires_approval: bool = False
    reason: str = ""
