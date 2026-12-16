from __future__ import annotations

from functools import lru_cache

import yaml

from .config import ROOT_DIR

SKILLS_PATH = ROOT_DIR / "skills" / "agent_skills.yaml"


@lru_cache(maxsize=1)
def _load_skill_pack() -> dict:
    if not SKILLS_PATH.exists():
        raise RuntimeError("AI Army skill pack is missing.")
    with SKILLS_PATH.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file) or {}
    if not isinstance(data.get("agents"), dict):
        raise RuntimeError("AI Army skill pack has an invalid agents section.")
    return data


def get_agent_skill(agent_id: str) -> dict:
    item = _load_skill_pack()["agents"].get(agent_id)
    if not isinstance(item, dict):
        raise ValueError(f"No skills are configured for agent: {agent_id}")
    return {
        "id": agent_id,
        "name": str(item.get("name", agent_id.upper())),
        "title": str(item.get("title", "Specialist")),
        "skills": [str(value) for value in item.get("skills", [])],
        "instructions": str(item.get("instructions", "")),
    }


def list_agent_skills() -> list[dict]:
    return [
        {"id": agent_id, "name": str(item.get("name", agent_id.upper())),
         "title": str(item.get("title", "Specialist")),
         "skills": [str(value) for value in item.get("skills", [])]}
        for agent_id, item in _load_skill_pack()["agents"].items()
        if isinstance(item, dict)
    ]
