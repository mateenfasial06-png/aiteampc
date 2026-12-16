"""Load and validate the nine configured specialist profiles."""
from __future__ import annotations
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config" / "agent_registry.yaml"
EXPECTED = {"maximus", "falcon", "blaze", "ares", "titan", "axel", "hunter", "nolan", "orion"}


def load_catalog() -> dict[str, dict]:
    if not REGISTRY.exists():
        raise RuntimeError("Agent registry not found.")
    with REGISTRY.open("r", encoding="utf-8") as handle:
        document = yaml.safe_load(handle) or {}
    entries = document.get("agents", [])
    catalog = {str(item["id"]): item for item in entries if isinstance(item, dict) and "id" in item}
    if set(catalog) != EXPECTED or len(entries) != 9:
        raise RuntimeError("AI Army must define exactly the nine approved agent profiles.")
    return catalog
