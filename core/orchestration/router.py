"""Validated, resource-aware specialist routing from the single YAML task-router config."""
from pathlib import Path

import yaml

from core.agents.catalog import load_catalog

ROOT = Path(__file__).resolve().parents[2]
ROUTER = ROOT / "config" / "task_router.yaml"
MAX_SAFE_PLAN_STEPS = 8
MAX_SAFE_HANDOFFS = 8


def load_routing_policy() -> dict:
    """Load routing policy and fail closed on invalid or unsafe limits."""
    if not ROUTER.is_file():
        raise RuntimeError("Task router configuration is missing.")
    with ROUTER.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict) or not isinstance(data.get("routing"), dict):
        raise RuntimeError("Task router configuration must contain a routing mapping.")

    routing = data["routing"]
    required_true = ("require_plan_review", "require_explicit_run_start", "stop_on_dependency_failure")
    if any(routing.get(key) is not True for key in required_true):
        raise RuntimeError("Unsafe routing configuration: review, explicit start and stop-on-failure must remain enabled.")

    catalog = load_catalog()
    for key in ("default_agent", "coordinator"):
        value = routing.get(key)
        if not isinstance(value, str) or value not in catalog:
            raise RuntimeError(f"Task router has an invalid {key} agent.")

    limits = {
        "max_plan_steps": (1, MAX_SAFE_PLAN_STEPS),
        "max_handoffs_per_task": (1, MAX_SAFE_HANDOFFS),
        "max_retries_per_step": (0, 2),
        "max_concurrent_model_tasks": (1, 1),
    }
    for key, (minimum, maximum) in limits.items():
        value = routing.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
            raise RuntimeError(f"Task router has an unsafe {key} limit.")

    specialists = data.get("specialists")
    if not isinstance(specialists, dict) or not specialists:
        raise RuntimeError("Task router specialist assignments are missing.")
    for category, agent_id in specialists.items():
        if (not isinstance(category, str) or not category.strip()
                or not isinstance(agent_id, str) or agent_id not in catalog):
            raise RuntimeError("Task router contains an unknown specialist assignment.")
        if agent_id in {routing["coordinator"], routing["default_agent"]}:
            continue
        if not catalog[agent_id].get("skills"):
            raise RuntimeError(f"Routed specialist {agent_id} has no registered skills.")
    return data
