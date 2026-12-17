"""Validated registry for versioned, declarative AI Army skill packages."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

CATALOG_PATH = Path(__file__).resolve().parents[2] / "skills" / "packages" / "catalog.yaml"
VALID_AGENTS = {"maximus", "falcon", "blaze", "ares", "titan", "axel", "hunter", "nolan", "orion"}
VALID_SCOPES = {"user", "agent_private", "team_shared", "project", "knowledge"}
VALID_RISKS = {"low", "controlled", "restricted_analysis"}


@lru_cache(maxsize=1)
def load_skill_packages() -> dict[str, dict[str, Any]]:
    if not CATALOG_PATH.is_file():
        raise RuntimeError("Skill package catalogue is missing.")
    with CATALOG_PATH.open("r", encoding="utf-8") as handle:
        document = yaml.safe_load(handle) or {}
    if not isinstance(document, dict) or document.get("version") != 1:
        raise RuntimeError("Unsupported skill package catalogue version.")
    rows = document.get("skills")
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("Skill package catalogue is empty or malformed.")
    packages: dict[str, dict[str, Any]] = {}
    required = {
        "id", "name", "version", "department", "owner_agent", "purpose",
        "supported_tasks", "exclusions", "prerequisites", "workflow",
        "required_tools", "external_sources", "memory_scopes", "risk_class",
        "permission_requirements", "input_schema", "output_schema",
        "quality_checks", "references", "last_reviewed", "enabled", "executable",
    }
    for item in rows:
        if not isinstance(item, dict) or not required.issubset(item):
            raise RuntimeError("A skill package is missing required metadata.")
        skill_id = item["id"]
        if not isinstance(skill_id, str) or not skill_id or len(skill_id) > 160 or skill_id in packages:
            raise RuntimeError("Skill package IDs must be unique non-empty strings.")
        if item["owner_agent"] not in VALID_AGENTS:
            raise RuntimeError(f"Skill package has an unknown owner: {skill_id}")
        if item["risk_class"] not in VALID_RISKS:
            raise RuntimeError(f"Skill package has an invalid risk class: {skill_id}")
        if not isinstance(item["memory_scopes"], list) or not set(item["memory_scopes"]).issubset(VALID_SCOPES):
            raise RuntimeError(f"Skill package has invalid memory scopes: {skill_id}")
        if item["executable"] is not False:
            raise RuntimeError("Executable skill packages are disabled by policy.")
        if not isinstance(item["enabled"], bool):
            raise RuntimeError(f"Skill package enabled flag is invalid: {skill_id}")
        for field in ("workflow", "quality_checks", "supported_tasks", "exclusions"):
            if not isinstance(item[field], list) or not item[field]:
                raise RuntimeError(f"Skill package field {field} must be a non-empty list.")
        packages[skill_id] = item
    return packages


def list_skill_packages(*, agent_id: str | None = None, department: str | None = None,
                        include_disabled: bool = False) -> list[dict[str, Any]]:
    result = []
    for item in load_skill_packages().values():
        if not include_disabled and not item["enabled"]:
            continue
        if agent_id and item["owner_agent"] != agent_id:
            continue
        if department and item["department"].casefold() != department.casefold():
            continue
        result.append(item)
    return sorted(result, key=lambda item: (item["department"], item["name"]))


def get_skill_package(skill_id: str) -> dict[str, Any]:
    item = load_skill_packages().get(skill_id)
    if not item or not item["enabled"]:
        raise KeyError("Skill package not found or disabled.")
    return item
