"""Validated, local model-provider routing policy.

This module describes permitted provider order and bounded task budgets. It
does not silently switch providers or make network requests; provider execution
remains in apps.backend.app.providers.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "model_routing.yaml"
SUPPORTED_PROVIDERS = {"groq", "gemini"}
SUPPORTED_TASKS = {
    "conversation", "planning", "coding", "research",
    "structured_review", "vision",
}


def task_type_for_agent(agent_id: str) -> str:
    """Map canonical specialist roles to the task budget they are allowed to use."""
    mapping = {
        "falcon": "planning",
        "axel": "coding",
        "ares": "research",
        "titan": "research",
        "hunter": "research",
        "blaze": "structured_review",
        "nolan": "structured_review",
        "orion": "structured_review",
        "maximus": "conversation",
    }
    if agent_id not in mapping:
        raise ValueError("Unknown agent identity for model routing.")
    return mapping[agent_id]


def resolve_model_route(task: str, provider: str) -> dict[str, Any]:
    """Resolve a user-visible provider choice without silent fallback."""
    policy = load_model_routing()
    if task not in policy["tasks"]:
        raise ValueError("Unsupported model task category.")
    if provider not in policy["tasks"][task]["providers"]:
        raise ValueError(f"{provider} is not allowed for the {task} task category.")
    return {
        "task": task,
        "provider": provider,
        "max_output_tokens": policy["tasks"][task]["max_output_tokens"],
        "timeout_seconds": policy["limits"]["request_timeout_seconds"],
        "automatic_fallback": False,
    }


def load_model_routing() -> dict[str, Any]:
    if not CONFIG.is_file():
        raise RuntimeError("Model routing configuration is missing.")
    try:
        with CONFIG.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
    except yaml.YAMLError as exc:
        raise RuntimeError("Model routing configuration contains invalid YAML.") from exc

    if not isinstance(data, dict) or data.get("version") != 1:
        raise RuntimeError("Model routing configuration must declare version 1.")

    providers = data.get("providers")
    tasks = data.get("tasks")
    limits = data.get("limits")
    if not isinstance(providers, dict) or not isinstance(tasks, dict) or not isinstance(limits, dict):
        raise RuntimeError("Model routing configuration is incomplete.")

    allowed = providers.get("allowed")
    default_order = providers.get("default_order")
    vision_order = providers.get("vision_order")
    if (not isinstance(allowed, list) or not allowed
            or any(item not in SUPPORTED_PROVIDERS for item in allowed)
            or len(allowed) != len(set(allowed))):
        raise RuntimeError("Only unique supported providers may be enabled.")
    if (not isinstance(default_order, list) or not default_order
            or any(item not in allowed for item in default_order)):
        raise RuntimeError("Default provider order must use enabled providers.")
    if vision_order != ["gemini"] or "gemini" not in allowed:
        raise RuntimeError("Screenshot vision is restricted to the Gemini provider.")

    if set(tasks) != SUPPORTED_TASKS:
        raise RuntimeError("Model routing must define every approved task category.")
    normalized_tasks: dict[str, dict[str, Any]] = {}
    for task, settings in tasks.items():
        if not isinstance(settings, dict):
            raise RuntimeError(f"Routing for {task!r} must be a mapping.")
        order = settings.get("providers")
        tokens = settings.get("max_output_tokens")
        if (not isinstance(order, list) or not order
                or any(provider not in allowed for provider in order)):
            raise RuntimeError(f"Routing for {task!r} contains an unsupported provider.")
        if task == "vision" and order != ["gemini"]:
            raise RuntimeError("Vision tasks may only use Gemini.")
        if not isinstance(tokens, int) or isinstance(tokens, bool) or not 256 <= tokens <= 16384:
            raise RuntimeError(f"Routing token budget for {task!r} is outside safe bounds.")
        normalized_tasks[task] = {
            "providers": list(order),
            "max_output_tokens": tokens,
        }

    concurrency = limits.get("max_concurrent_requests")
    timeout = limits.get("request_timeout_seconds")
    retries = limits.get("retry_attempts")
    if not isinstance(concurrency, int) or isinstance(concurrency, bool) or not 1 <= concurrency <= 2:
        raise RuntimeError("Model concurrency must be between one and two.")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 5 <= timeout <= 90:
        raise RuntimeError("Model request timeout must be between 5 and 90 seconds.")
    if retries != 0:
        raise RuntimeError("Automatic provider retries are disabled in the approved baseline.")
    if providers.get("automatic_fallback") is not False:
        raise RuntimeError("Automatic provider switching must remain disabled.")
    if providers.get("require_configured_key") is not True:
        raise RuntimeError("A provider key must be configured before use.")
    if limits.get("user_must_be_informed_on_provider_switch") is not True:
        raise RuntimeError("Provider changes must be visible to the user.")

    return {
        "version": 1,
        "providers": {
            "allowed": list(allowed),
            "default_order": list(default_order),
            "vision_order": list(vision_order),
            "automatic_fallback": False,
            "require_configured_key": True,
        },
        "tasks": normalized_tasks,
        "limits": {
            "max_concurrent_requests": concurrency,
            "request_timeout_seconds": timeout,
            "retry_attempts": 0,
            "user_must_be_informed_on_provider_switch": True,
        },
    }
