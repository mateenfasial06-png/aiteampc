"""Compatibility API for the canonical shared agent catalogue.

All YAML parsing and validation lives in core.agents.catalog. This module
preserves the backend's existing get_agents()/get_agent_ids() interface.
"""
from __future__ import annotations

from functools import lru_cache

from core.agents.catalog import get_agent_profiles


@lru_cache(maxsize=1)
def get_agents() -> list[dict]:
    return get_agent_profiles()


def get_agent_ids() -> set[str]:
    return {agent["id"] for agent in get_agents()}
