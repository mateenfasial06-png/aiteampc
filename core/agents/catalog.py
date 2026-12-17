"""Canonical loader and validator for the nine configured AI Army agents."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config" / "agent_registry.yaml"
EXPECTED = frozenset({
    "maximus", "falcon", "blaze", "ares", "titan",
    "axel", "hunter", "nolan", "orion",
})
REQUIRED = frozenset({"id", "name", "role", "accent", "permissions_profile"})


@lru_cache(maxsize=4)
def load_profiles(registry_path: Path | None = None) -> tuple[dict[str, Any], ...]:
    """Load one validated profile list for both the API and shared core."""
    path = Path(registry_path) if registry_path is not None else REGISTRY
    if not path.is_file():
        raise RuntimeError(f"Agent registry not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        document = yaml.safe_load(handle) or {}
    if not isinstance(document, dict):
        raise RuntimeError("Agent registry must contain a YAML mapping.")

    entries = document.get("agents")
    if not isinstance(entries, list) or len(entries) != len(EXPECTED):
        raise RuntimeError("Agent registry must contain exactly the nine approved agent profiles.")

    profiles: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in entries:
        if not isinstance(item, dict) or not REQUIRED.issubset(item):
            raise RuntimeError("An agent profile is missing required fields.")
        agent_id = str(item["id"]).strip().lower()
        if not agent_id or agent_id in seen:
            raise RuntimeError(f"Duplicate or empty agent id: {agent_id or '<empty>'}")
        if not all(str(item[key]).strip() for key in REQUIRED):
            raise RuntimeError(f"Agent profile {agent_id} contains an empty required field.")
        skills = item.get("skills", [])
        if not isinstance(skills, list):
            raise RuntimeError(f"Agent profile {agent_id} has an invalid skills list.")
        normalized = dict(item)
        normalized.update({
            "id": agent_id,
            "name": str(item["name"]),
            "role": str(item["role"]),
            "accent": str(item["accent"]),
            "permissions_profile": str(item["permissions_profile"]),
            "identity": str(item.get("identity", "male_persona")),
            "persona": str(item.get("persona", "")),
            "voice_preference": str(item.get("voice_preference", "male_sounding_if_available")),
            "skills": [str(skill) for skill in skills if isinstance(skill, str)],
        })
        profiles.append(normalized)
        seen.add(agent_id)

    if seen != EXPECTED:
        missing = ", ".join(sorted(EXPECTED - seen))
        unexpected = ", ".join(sorted(seen - EXPECTED))
        raise RuntimeError(
            "Agent registry does not match the approved nine-agent roster. "
            f"Missing: {missing or 'none'}; unexpected: {unexpected or 'none'}."
        )
    return tuple(profiles)


def load_catalog(registry_path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Return the canonical profiles keyed by agent ID."""
    return {profile["id"]: dict(profile) for profile in load_profiles(registry_path)}
