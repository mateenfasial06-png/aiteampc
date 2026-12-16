"""Load the declared capability catalogue; declarations are not executable tools."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "config" / "tool_catalog.yaml"


def load_tool_catalog() -> dict:
    if not CATALOG.exists():
        raise RuntimeError("Tool catalogue is missing; tool execution must remain disabled.")
    with CATALOG.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    tools = data.get("tools")
    if not isinstance(tools, dict):
        raise RuntimeError("Tool catalogue has invalid structure.")
    return tools
