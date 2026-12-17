"""Validated registry for versioned, declarative AI Army skill packages."""
from __future__ import annotations

from functools import lru_cache
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

try:
    from app.database import get_connection, record_audit_event
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection, record_audit_event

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
        "quality_checks", "references", "last_reviewed", "enabled", "executable", "instructions", "deliverables",
    }
    for item in rows:
        if not isinstance(item, dict) or not required.issubset(item):
            raise RuntimeError("A skill package is missing required metadata.")
        skill_id = item["id"]
        if not isinstance(skill_id, str) or not skill_id or len(skill_id) > 160 or skill_id in packages:
            raise RuntimeError("Skill package IDs must be unique non-empty strings.")
        if not isinstance(item["owner_agent"], str) or item["owner_agent"] not in VALID_AGENTS:
            raise RuntimeError(f"Skill package has an unknown owner: {skill_id}")
        if not isinstance(item["risk_class"], str) or item["risk_class"] not in VALID_RISKS:
            raise RuntimeError(f"Skill package has an invalid risk class: {skill_id}")
        if (not isinstance(item["memory_scopes"], list) or not item["memory_scopes"]
                or any(not isinstance(scope, str) for scope in item["memory_scopes"])
                or not set(item["memory_scopes"]).issubset(VALID_SCOPES)
                or len(set(item["memory_scopes"])) != len(item["memory_scopes"])):
            raise RuntimeError(f"Skill package has invalid memory scopes: {skill_id}")
        if item["executable"] is not False:
            raise RuntimeError("Executable skill packages are disabled by policy.")
        if not isinstance(item["enabled"], bool):
            raise RuntimeError(f"Skill package enabled flag is invalid: {skill_id}")
        for field in ("name", "version", "department", "purpose", "instructions", "last_reviewed"):
            if not isinstance(item[field], str) or not item[field].strip() or len(item[field]) > 5000:
                raise RuntimeError(f"Skill package field {field} is invalid: {skill_id}")
        for field in ("workflow", "quality_checks", "supported_tasks", "exclusions",
                      "deliverables", "permission_requirements", "references"):
            if (not isinstance(item[field], list) or not item[field] or len(item[field]) > 40
                    or any(not isinstance(value, str) or not value.strip() or len(value) > 5000
                           for value in item[field])):
                raise RuntimeError(f"Skill package field {field} must be a bounded non-empty text list.")
        for field in ("prerequisites", "required_tools", "external_sources"):
            if (not isinstance(item[field], list) or len(item[field]) > 40
                    or any(not isinstance(value, str) or len(value) > 500 for value in item[field])):
                raise RuntimeError(f"Skill package field {field} must be a bounded text list.")
        for field in ("input_schema", "output_schema"):
            if not isinstance(item[field], dict) or item[field].get("type") != "object":
                raise RuntimeError(f"Skill package field {field} must declare an object schema: {skill_id}")
        packages[skill_id] = item
    # Preserve every shipped version once, then apply an owner-selected rollback snapshot.
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        for package in packages.values():
            connection.execute(
                """INSERT OR IGNORE INTO skill_package_versions
                   (skill_id,version,package_json,created_at,created_by)
                   VALUES(?,?,?,?,?)""",
                (package["id"], package["version"],
                 json.dumps(package, ensure_ascii=False, sort_keys=True), now, "built_in_catalog"),
            )
        version_states = connection.execute(
            "SELECT skill_id,active_version FROM skill_package_version_state"
        ).fetchall()
        version_rows = connection.execute(
            "SELECT skill_id,version,package_json FROM skill_package_versions"
        ).fetchall()
        states = connection.execute("SELECT skill_id,enabled FROM skill_package_state").fetchall()
    snapshots = {(row["skill_id"], row["version"]): row["package_json"] for row in version_rows}
    for state in version_states:
        key = (state["skill_id"], state["active_version"])
        raw = snapshots.get(key)
        if state["skill_id"] not in packages or raw is None:
            continue
        try:
            snapshot = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if (isinstance(snapshot, dict) and snapshot.get("id") == state["skill_id"]
                and snapshot.get("version") == state["active_version"]
                and snapshot.get("executable") is False):
            packages[state["skill_id"]] = snapshot
    for state in states:
        if state["skill_id"] in packages:
            packages[state["skill_id"]]["enabled"] = bool(state["enabled"])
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


def set_skill_package_enabled(skill_id: str, enabled: bool, *, actor: str = "local_user") -> dict[str, Any]:
    if not isinstance(enabled, bool):
        raise ValueError("Skill enabled state must be true or false.")
    packages = load_skill_packages()
    if skill_id not in packages:
        raise KeyError("Skill package not found.")
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO skill_package_state(skill_id,enabled,updated_at,updated_by)
               VALUES(?,?,?,?)
               ON CONFLICT(skill_id) DO UPDATE SET enabled=excluded.enabled,
               updated_at=excluded.updated_at, updated_by=excluded.updated_by""",
            (skill_id, 1 if enabled else 0, now, actor),
        )
    record_audit_event("skill_package_state_changed", actor=actor, target=skill_id,
                       outcome="success", metadata={"enabled": enabled})
    load_skill_packages.cache_clear()
    return {"id": skill_id, "enabled": enabled, "updated_at": now}


def list_skill_package_versions(skill_id: str) -> list[dict[str, Any]]:
    packages = load_skill_packages()
    if skill_id not in packages:
        raise KeyError("Skill package not found.")
    with get_connection() as connection:
        active = connection.execute(
            "SELECT active_version FROM skill_package_version_state WHERE skill_id=?", (skill_id,)
        ).fetchone()
        rows = connection.execute(
            """SELECT version,created_at,created_by FROM skill_package_versions
               WHERE skill_id=? ORDER BY created_at DESC,version DESC""",
            (skill_id,),
        ).fetchall()
    active_version = active["active_version"] if active else packages[skill_id]["version"]
    return [
        {"skill_id": skill_id, "version": row["version"], "created_at": row["created_at"],
         "created_by": row["created_by"], "active": row["version"] == active_version}
        for row in rows
    ]


def rollback_skill_package_version(skill_id: str, version: str, *, actor: str = "local_user") -> dict[str, Any]:
    if not isinstance(version, str) or not version.strip() or len(version) > 40:
        raise ValueError("A valid skill package version is required.")
    packages = load_skill_packages()
    if skill_id not in packages:
        raise KeyError("Skill package not found.")
    with get_connection() as connection:
        row = connection.execute(
            "SELECT package_json FROM skill_package_versions WHERE skill_id=? AND version=?",
            (skill_id, version),
        ).fetchone()
        if row is None:
            raise KeyError("Requested skill package version is not available.")
        try:
            snapshot = json.loads(row["package_json"])
        except (TypeError, ValueError) as exc:
            raise ValueError("Stored skill package version is malformed.") from exc
        required = {
            "id", "name", "version", "department", "owner_agent", "purpose",
            "supported_tasks", "exclusions", "prerequisites", "workflow",
            "required_tools", "external_sources", "memory_scopes", "risk_class",
            "permission_requirements", "input_schema", "output_schema",
            "quality_checks", "references", "last_reviewed", "enabled",
            "executable", "instructions", "deliverables",
        }
        if (not isinstance(snapshot, dict) or set(snapshot) != required
                or snapshot.get("id") != skill_id or snapshot.get("version") != version
                or snapshot.get("executable") is not False
                or snapshot.get("owner_agent") != packages[skill_id]["owner_agent"]
                or snapshot.get("owner_agent") not in VALID_AGENTS
                or snapshot.get("risk_class") not in VALID_RISKS
                or not isinstance(snapshot.get("memory_scopes"), list)
                or not snapshot["memory_scopes"]
                or not set(snapshot["memory_scopes"]).issubset(VALID_SCOPES)
                or not isinstance(snapshot.get("enabled"), bool)):
            raise ValueError("Stored skill package version failed identity or safety validation.")
        for field in ("name", "version", "department", "purpose", "instructions", "last_reviewed"):
            if not isinstance(snapshot.get(field), str) or not snapshot[field].strip() or len(snapshot[field]) > 5000:
                raise ValueError(f"Stored skill package has invalid {field}.")
        for field in ("workflow", "quality_checks", "supported_tasks", "exclusions",
                      "deliverables", "permission_requirements", "references"):
            if not isinstance(snapshot.get(field), list) or not snapshot[field]:
                raise ValueError(f"Stored skill package has invalid {field}.")
        for field in ("prerequisites", "required_tools", "external_sources"):
            if not isinstance(snapshot.get(field), list):
                raise ValueError(f"Stored skill package has invalid {field}.")
        for field in ("input_schema", "output_schema"):
            if not isinstance(snapshot.get(field), dict) or snapshot[field].get("type") != "object":
                raise ValueError(f"Stored skill package has invalid {field}.")
        now = datetime.now(timezone.utc).isoformat()
        connection.execute(
            """INSERT INTO skill_package_version_state(skill_id,active_version,updated_at,updated_by)
               VALUES(?,?,?,?) ON CONFLICT(skill_id) DO UPDATE SET
               active_version=excluded.active_version,updated_at=excluded.updated_at,
               updated_by=excluded.updated_by""",
            (skill_id, version, now, actor),
        )
    load_skill_packages.cache_clear()
    record_audit_event("skill_package_version_rolled_back", actor=actor, target=skill_id,
                       outcome="success", metadata={"version": version})
    return {"skill_id": skill_id, "active_version": version, "updated_at": now}


def suggest_skill_packages(query: str, *, limit: int = 40) -> list[dict[str, Any]]:
    """Return a bounded, relevance-ranked catalogue for FALCON planning."""
    if not 1 <= limit <= 80:
        raise ValueError("Skill suggestion limit must be between 1 and 80.")
    terms = {
        token for token in "".join(ch.lower() if ch.isalnum() else " " for ch in query).split()
        if len(token) >= 3
    }
    packages = list_skill_packages()
    if not terms:
        return packages[:limit]
    ranked = []
    for item in packages:
        name = item["name"].casefold()
        department = item["department"].casefold()
        purpose = item["purpose"].casefold()
        score = sum(5 for term in terms if term in name)
        score += sum(3 for term in terms if term in department)
        score += sum(1 for term in terms if term in purpose)
        if score:
            ranked.append((score, item))
    ranked.sort(key=lambda pair: (pair[0], pair[1]["name"]), reverse=True)
    return [item for _, item in ranked[:limit]] or packages[:limit]


def get_skill_package(skill_id: str) -> dict[str, Any]:
    item = load_skill_packages().get(skill_id)
    if not item or not item["enabled"]:
        raise KeyError("Skill package not found or disabled.")
    return item


def resolve_agent_skills(agent_id: str, skill_ids: list[str] | None = None) -> list[dict[str, Any]]:
    """Resolve only enabled packages owned by this agent; reject cross-agent skill injection."""
    if agent_id not in VALID_AGENTS:
        raise ValueError("Unknown agent identity.")
    requested = list(dict.fromkeys(skill_ids or []))
    if len(requested) > 5:
        raise ValueError("A chat turn may activate at most five skill packages.")
    packages = load_skill_packages()
    selected = []
    for skill_id in requested:
        item = packages.get(skill_id)
        if item is None or not item.get("enabled"):
            raise KeyError(f"Skill package is unavailable: {skill_id}")
        if item.get("owner_agent") != agent_id:
            raise PermissionError("An agent cannot activate another agent's private skill package.")
        selected.append(item)
    return selected


def build_skill_context(agent_id: str, skill_ids: list[str] | None = None) -> str:
    """Create bounded, declarative instructions for selected skill packages."""
    selected = resolve_agent_skills(agent_id, skill_ids)
    blocks = []
    for item in selected:
        workflow = "\\n".join(f"- {str(step)[:500]}" for step in item["workflow"][:12])
        checks = "\\n".join(f"- {str(check)[:500]}" for check in item["quality_checks"][:12])
        instructions = str(item["instructions"])[:2500]
        deliverables = "\\n".join(f"- {str(value)[:300]}" for value in item["deliverables"][:8])
        exclusions = "\\n".join(f"- {str(value)[:300]}" for value in item["exclusions"][:8])
        blocks.append(
            f"SKILL: {item['name']} (ID: {item['id']}, version {item['version']})\\n"
            f"Purpose: {str(item['purpose'])[:1200]}\\n"
            f"Instructions: {instructions}\\n"
            f"Supported tasks: {', '.join(str(x)[:120] for x in item['supported_tasks'][:12])}\\n"
            f"Workflow:\\n{workflow}\\nQuality checks:\\n{checks}\\n"
            f"Deliverables:\\n{deliverables}\\nExclusions:\\n{exclusions}\\n"
            f"Risk class: {item['risk_class']}. "
            "This package is declarative guidance, not additional tool permission."
        )
    return "\\n\\n".join(blocks)
