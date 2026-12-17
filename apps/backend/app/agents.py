from __future__ import annotations

from functools import lru_cache

from core.agents.catalog import load_profiles

from .config import AGENT_REGISTRY_PATH


@lru_cache(maxsize=1)
def get_agents() -> list[dict]:
    """Compatibility API backed by the shared canonical agent registry."""
    return [
        {
            "id": profile["id"],
            "name": profile["name"],
            "role": profile["role"],
            "accent": profile["accent"],
            "permissions_profile": profile["permissions_profile"],
            "identity": profile["identity"],
            "persona": profile["persona"],
            "voice_preference": profile["voice_preference"],
            "skills": list(profile["skills"]),
        }
        for profile in load_profiles(AGENT_REGISTRY_PATH)
    ]


def get_agent_ids() -> set[str]:
    return {agent["id"] for agent in get_agents()}
