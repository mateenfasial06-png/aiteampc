"""Cooperative deadlines for synchronous local tool adapters."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from collections.abc import Iterator

_deadline: ContextVar[float | None] = ContextVar("ai_army_tool_deadline", default=None)

# Terminal subprocesses have their own 120-second kill timeout. This budget
# leaves a small margin for process cleanup and result collection.
_ACTION_BUDGETS = {
    "desktop": 45.0,
    "browser": 45.0,
    "filesystem": 20.0,
    "terminal": 125.0,
    "applications": 30.0,
    "system": 20.0,
    "processes": 10.0,
}


def budget_for(tool_name: str) -> float:
    return _ACTION_BUDGETS.get(tool_name, 15.0)


@contextmanager
def tool_deadline(seconds: float) -> Iterator[None]:
    if seconds <= 0:
        raise ValueError("Tool execution budget must be positive.")
    token = _deadline.set(monotonic() + seconds)
    try:
        yield
    finally:
        _deadline.reset(token)


def check_tool_deadline() -> None:
    deadline = _deadline.get()
    if deadline is not None and monotonic() >= deadline:
        raise TimeoutError("Tool operation exceeded its cooperative execution deadline.")
