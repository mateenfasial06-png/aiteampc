"""Resource-aware specialist routing from the single YAML task-router config."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
ROUTER = ROOT / "config" / "task_router.yaml"


def load_routing_policy() -> dict:
    if not ROUTER.exists():
        raise RuntimeError("Task router configuration is missing.")
    with ROUTER.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    routing = data.get("routing", {})
    if not routing.get("require_plan_review", True) or not routing.get("require_explicit_run_start", True):
        raise RuntimeError("Unsafe routing configuration: plan review and explicit run start must remain enabled.")
    return data
