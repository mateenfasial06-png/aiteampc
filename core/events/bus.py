"""Small in-process event bus; persistence belongs to the audit/event store."""
from __future__ import annotations
from collections import defaultdict
from collections.abc import Callable
from threading import RLock
from typing import Any


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[dict[str, Any]], None]]] = defaultdict(list)
        self._lock = RLock()

    def subscribe(self, event_type: str, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            self._subscribers[event_type].append(callback)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        with self._lock:
            listeners = tuple(self._subscribers.get(event_type, ())) + tuple(self._subscribers.get("*", ()))
        for callback in listeners:
            callback(dict(payload))
