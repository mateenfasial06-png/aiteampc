"""Read-only process visibility limited to AI Army's own process tree."""
from __future__ import annotations
import os
import psutil


def _managed_processes() -> list[psutil.Process]:
    root = psutil.Process(os.getpid())
    try:
        return [root, *root.children(recursive=True)]
    except (psutil.Error, OSError):
        return [root]


def list_ai_army_processes() -> dict:
    items = []
    for process in _managed_processes():
        try:
            items.append({
                "pid": process.pid,
                "name": process.name()[:120],
                "status": process.status(),
                "created_at": process.create_time(),
            })
        except (psutil.Error, OSError):
            continue
    return {"scope": "AI Army process tree only; no command lines or environment variables.", "processes": items}


def inspect_process(pid: int) -> dict:
    process = next((item for item in _managed_processes() if item.pid == int(pid)), None)
    if process is None:
        raise ValueError("Only AI Army-owned processes may be inspected by this adapter.")
    try:
        return {
            "pid": process.pid,
            "name": process.name()[:120],
            "status": process.status(),
            "cpu_percent": process.cpu_percent(interval=None),
            "memory_rss_bytes": process.memory_info().rss,
            "created_at": process.create_time(),
        }
    except (psutil.Error, OSError) as exc:
        raise RuntimeError("The managed process is no longer available.") from exc
