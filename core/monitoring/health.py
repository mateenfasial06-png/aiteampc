"""Honest process health snapshot without fabricated metrics."""
from __future__ import annotations
import os
import platform
from datetime import datetime, timezone


def snapshot() -> dict[str, str]:
    return {
        "status": "online",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "process_id": str(os.getpid()),
    }
