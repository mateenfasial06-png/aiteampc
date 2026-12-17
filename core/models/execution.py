"""Shared bounded gate for all hosted model requests."""
from __future__ import annotations

from contextlib import contextmanager
from threading import BoundedSemaphore

from core.models.routing import load_model_routing

_POLICY = load_model_routing()
_GATE = BoundedSemaphore(_POLICY["limits"]["max_concurrent_requests"])


@contextmanager
def model_request_slot(timeout_seconds: int | None = None):
    timeout = timeout_seconds or _POLICY["limits"]["request_timeout_seconds"]
    if not _GATE.acquire(timeout=timeout):
        raise TimeoutError("AI Army model request queue is busy; try again shortly.")
    try:
        yield
    finally:
        _GATE.release()
