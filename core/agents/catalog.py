"""Canonical loader and validator for the nine approved agent profiles.

The YAML registry is the single source of truth. API and core callers must
consume this module rather than independently parsing the file.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config" / "agent_registry.yaml"
EXPECTED = (
    "maximus",
    "falcon",
    "blaze",
    "ares",
    "titan",
    "axel",
    "hunter",
    "nolan",
    "orion",
)
REQUIRED_FIELDS = {"id", "name", "role", "accent", "permissions_profile"}
OPTIONAL_STRING_FIELDS = {
    "identity",
    "persona",
    "voice_preference",
}


def _validate_profile(item: Any, index: int) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise RuntimeError(f"Agent profile at position {index} must be a mapping.")
    missing = REQUIRED_FIELDS.difference(item)
    if missing:
        raise RuntimeError(
            f"Agent profile at position {index} is missing: {', '.join(sorted(missing))}."
        )

    profile = dict(item)
    for field in REQUIRED_FIELDS:
        value = profile[field]
        if not isinstance(value, str) or not value.strip():
            raise RuntimeError(
                f"Agent profile at position {index} has an invalid {field!r}."
            )

    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", profile["accent"]):
        raise RuntimeError(
            f"Agent {profile['id']!r} accent must be a six-digit hex color."
        )

    for field in OPTIONAL_STRING_FIELDS:
        if field in profile and not isinstance(profile[field], str):
            raise RuntimeError(
                f"Agent {profile['id']!r} field {field!r} must be text."
            )

    skills = profile.get("skills", [])
    if not isinstance(skills, list) or any(
        not isinstance(skill, str) or not skill.strip() for skill in skills
    ):
        raise RuntimeError(f"Agent {profile['id']!r} skills must be a list of names.")
    if len(skills) != len(set(skills)):
        raise RuntimeError(f"Agent {profile['id']!r} contains duplicate skills.")

    profile.setdefault("identity", "male_persona")
    profile.setdefault("persona", "")
    profile.setdefault("voice_preference", "male_sounding_if_available")
    profile["skills"] = list(skills)
    return profile


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, dict[str, Any]]:
    """Load validated profiles, keyed by stable agent ID."""
    if not REGISTRY.is_file():
        raise RuntimeError(f"Agent registry not found: {REGISTRY}")

    try:
        with REGISTRY.open("r", encoding="utf-8") as handle:
            document = yaml.safe_load(handle) or {}
    except yaml.YAMLError as exc:
        raise RuntimeError("Agent registry contains invalid YAML.") from exc

    if not isinstance(document, dict) or document.get("version") != 1:
        raise RuntimeError("Agent registry must declare supported version 1.")

    entries = document.get("agents")
    if not isinstance(entries, list) or len(entries) != len(EXPECTED):
        raise RuntimeError("AI Army must define exactly the nine approved agent profiles.")

    catalog: dict[str, dict[str, Any]] = {}
    for index, raw_profile in enumerate(entries, start=1):
        profile = _validate_profile(raw_profile, index)
        agent_id = profile["id"]
        if agent_id in catalog:
            raise RuntimeError(f"Duplicate agent id: {agent_id}")
        catalog[agent_id] = profile

    if tuple(catalog) != EXPECTED:
        missing = sorted(set(EXPECTED).difference(catalog))
        unexpected = sorted(set(catalog).difference(EXPECTED))
        raise RuntimeError(
            "Agent registry IDs/order do not match the approved catalogue "
            f"(missing={missing}, unexpected={unexpected})."
        )
    return catalog


def get_agent_profiles() -> list[dict[str, Any]]:
    """Return profiles in the canonical display order."""
    return list(load_catalog().values())
