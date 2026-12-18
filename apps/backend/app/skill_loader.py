from __future__ import annotations

from functools import lru_cache

import yaml

from .config import ROOT_DIR

SKILLS_PATH = ROOT_DIR / "skills" / "agent_skills.yaml"
WORKFLOWS_PATH = ROOT_DIR / "skills" / "department_workflows.yaml"


@lru_cache(maxsize=1)
def _load_workflows() -> dict[str, list[dict]]:
    if not WORKFLOWS_PATH.is_file():
        raise RuntimeError("AI Army department workflows are missing.")
    with WORKFLOWS_PATH.open("r", encoding="utf-8") as handle:
        document = yaml.safe_load(handle) or {}
    agents = document.get("agents") if isinstance(document, dict) else None
    expected = {"maximus", "falcon", "blaze", "ares", "titan", "axel", "hunter", "nolan", "orion"}
    if not isinstance(agents, dict) or set(agents) != expected:
        raise RuntimeError("Department workflow registry must match all nine approved agents.")
    normalized: dict[str, list[dict]] = {}
    for agent_id, entries in agents.items():
        if not isinstance(entries, list) or not 1 <= len(entries) <= 8:
            raise RuntimeError(f"Agent {agent_id} must have 1-8 workflows.")
        seen: set[str] = set()
        normalized[agent_id] = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise RuntimeError(f"Agent {agent_id} has an invalid workflow.")
            required = {"id", "title", "trigger", "steps", "deliverable", "guardrails"}
            if not required.issubset(entry):
                raise RuntimeError(f"Agent {agent_id} has an incomplete workflow.")
            workflow_id = str(entry["id"]).strip().lower()
            steps = entry["steps"]
            if (not workflow_id or workflow_id in seen or len(workflow_id) > 48
                    or not str(entry["title"]).strip() or len(str(entry["title"])) > 100
                    or not str(entry["trigger"]).strip() or len(str(entry["trigger"])) > 240
                    or not isinstance(steps, list) or not 2 <= len(steps) <= 8
                    or any(not isinstance(step, str) or not step.strip() or len(step) > 240 for step in steps)
                    or not str(entry["deliverable"]).strip() or len(str(entry["deliverable"])) > 300
                    or not str(entry["guardrails"]).strip() or len(str(entry["guardrails"])) > 400):
                raise RuntimeError(f"Agent {agent_id} has an invalid workflow contract.")
            normalized[agent_id].append({
                "id": workflow_id, "title": str(entry["title"]).strip(),
                "trigger": str(entry["trigger"]).strip(),
                "steps": [step.strip() for step in steps],
                "deliverable": str(entry["deliverable"]).strip(),
                "guardrails": str(entry["guardrails"]).strip(),
            })
            seen.add(workflow_id)
    return normalized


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
        "workflows": _load_workflows().get(agent_id, []),
    }


def list_agent_skills() -> list[dict]:
    return [
        {"id": agent_id, "name": str(item.get("name", agent_id.upper())),
         "title": str(item.get("title", "Specialist")),
         "skills": [str(value) for value in item.get("skills", [])],
         "workflows": _load_workflows().get(agent_id, [])}
        for agent_id, item in _load_skill_pack()["agents"].items()
        if isinstance(item, dict)
    ]
