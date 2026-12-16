"""Single-process bounded runtime with cooperative global cancellation."""
from __future__ import annotations
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event, RLock
from typing import Callable, Any


class RuntimeManager:
    def __init__(self, max_workers: int = 1) -> None:
        if not 1 <= max_workers <= 4:
            raise ValueError("max_workers must be between 1 and 4.")
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="ai-army")
        self._stop = Event()
        self._lock = RLock()
        self._futures: set[Future] = set()
        self._closed = False

    @property
    def stop_event(self) -> Event:
        return self._stop

    def submit(self, function: Callable[..., Any], *args: Any, **kwargs: Any) -> Future:
        with self._lock:
            if self._closed or self._stop.is_set():
                raise RuntimeError("Runtime is stopped; restart AI Army before submitting work.")
            future = self._executor.submit(function, *args, **kwargs)
            self._futures.add(future)
            future.add_done_callback(self._discard)
            return future

    def _discard(self, future: Future) -> None:
        with self._lock:
            self._futures.discard(future)

    def emergency_stop(self) -> dict[str, int]:
        self._stop.set()
        with self._lock:
            futures = tuple(self._futures)
        cancelled = sum(1 for future in futures if future.cancel())
        return {"cancelled_before_start": cancelled, "in_flight": len(futures) - cancelled}

    def reset_emergency_stop(self) -> None:
        """Clear cooperative cancellation only when no runtime work is active."""
        with self._lock:
            if self._closed:
                raise RuntimeError("Runtime is shutting down and cannot be reset.")
            active = [future for future in self._futures if not future.done()]
            if active:
                raise RuntimeError("Cannot reset Emergency Stop while runtime tasks are active.")
            self._stop.clear()

    def shutdown(self) -> None:
        self.emergency_stop()
        with self._lock:
            self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)
