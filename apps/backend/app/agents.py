from __future__ import annotations

from functools import lru_cache

import yaml

from .config import AGENT_REGISTRY_PATH


@lru_cache(maxsize=1)
def get_agents() -> list[dict]:
    if not AGENT_REGISTRY_PATH.exists():
        raise RuntimeError(f"Agent registry not found: {AGENT_REGISTRY_PATH}")

    with AGENT_REGISTRY_PATH.open("r", encoding="utf-8") as file:
        document = yaml.safe_load(file) or {}

    agents = document.get("agents")
    if not isinstance(agents, list) or len(agents) != 9:
        raise RuntimeError("Agent registry must contain exactly nine agent profiles.")

    required = {"id", "name", "role", "accent", "permissions_profile"}
    normalized: list[dict[str, str]] = []
    seen_ids: set[str] = set()

    for item in agents:
        if not isinstance(item, dict) or not required.issubset(item):
            raise RuntimeError("An agent profile is missing required fields.")
        agent_id = str(item["id"])
        if agent_id in seen_ids:
            raise RuntimeError(f"Duplicate agent id: {agent_id}")
        seen_ids.add(agent_id)
        profile = {key: str(item[key]) for key in required}
        profile.update({
            "identity": str(item.get("identity", "male_persona")),
            "persona": str(item.get("persona", "")),
            "voice_preference": str(item.get("voice_preference", "male_sounding_if_available")),
            "skills": [str(skill) for skill in item.get("skills", []) if isinstance(skill, str)],
        })
        normalized.append(profile)

    return normalized


def get_agent_ids() -> set[str]:
    return {agent["id"] for agent in get_agents()}
