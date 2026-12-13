from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = Path(os.getenv("AI_ARMY_DATA_DIR", ROOT_DIR / "data")).resolve()
DATABASE_PATH = DATA_DIR / "ai_army.sqlite3"
AGENT_REGISTRY_PATH = CONFIG_DIR / "agent_registry.yaml"

APP_HOST = os.getenv("AI_ARMY_HOST", "127.0.0.1")
APP_PORT = int(os.getenv("AI_ARMY_PORT", "8000"))

# The service deliberately refuses non-loopback binds in this foundation build.
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}
if APP_HOST not in ALLOWED_HOSTS:
    raise RuntimeError(
        "AI Army backend must bind to loopback only until authentication is implemented."
    )
