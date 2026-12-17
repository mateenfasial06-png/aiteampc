"""SQLite-backed scoped memory with search, versioning, archive and scope checks."""
from __future__ import annotations
from uuid import uuid4
import json
from datetime import datetime, timezone
import math

from core.memory.scopes import MemoryScope

try:
    from app.database import get_connection, record_audit_event
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection, record_audit_event


VALID_CATEGORIES = {
    "user_preference", "agent_working", "team_decision", "project_requirement",
    "knowledge_reference", "task_activity", "finance_trading", "user_feedback",
    # Backward-compatible labels already present in older local databases.
    "preference", "project", "goal", "fact",
}


class MemoryStore:
    def create(self, *, scope: str, content: str, actor_agent_id: str,
               owner_agent_id: str = "", project_id: str = "", category: str = "fact",
               source_type: str = "user", source_ref: str = "",
               confidence: float = 1.0, sensitivity: str = "normal", expires_at: str | None = None,
               assigned_project_ids: set[str] | None = None) -> dict:
        selected = MemoryScope(scope)
        self._validate_write(selected, actor_agent_id, owner_agent_id, project_id, assigned_project_ids or set())
        value = content.strip()
        self._reject_secrets(value)
        self._validate_category(category)
        confidence_value, sensitivity_value, expiry_value = self._validate_metadata(confidence, sensitivity, expires_at)
        if not value or len(value) > 12000:
            raise ValueError("Memory content must contain 1-12000 characters.")
        if selected == MemoryScope.AGENT_PRIVATE and not owner_agent_id:
            raise ValueError("Agent-private memory requires an owner agent.")
        if selected == MemoryScope.PROJECT and not project_id:
            raise ValueError("Project memory requires a project ID.")
        if len(source_ref) > 1000 or len(source_type) > 80:
            raise ValueError("Memory metadata exceeds its size limit.")
        memory_id = str(uuid4())
        duplicate_id = None
        with get_connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            duplicate = connection.execute(
                """SELECT id FROM memory_entries
                   WHERE scope=? AND owner_agent_id=? AND project_id=?
                   AND lower(trim(content))=lower(trim(?)) AND archived_at IS NULL
                   LIMIT 1""",
                (selected.value, owner_agent_id, project_id, value),
            ).fetchone()
            if duplicate:
                duplicate_id = duplicate["id"]
            else:
                connection.execute(
                    """INSERT INTO memory_entries
                       (id, scope, owner_agent_id, project_id, content, category, source_type, source_ref,
                        confidence, sensitivity, expires_at, version, created_at, updated_at, archived_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'), NULL)""",
                    (memory_id, selected.value, owner_agent_id, project_id, value, category, source_type, source_ref,
                     confidence_value, sensitivity_value, expiry_value),
                )
        if duplicate_id:
            record_audit_event("memory_duplicate_skipped", actor=actor_agent_id,
                               target=duplicate_id, outcome="success",
                               metadata={"scope": selected.value, "category": category})
            return self.get(duplicate_id)
        record_audit_event("memory_created", actor=actor_agent_id, target=memory_id,
                           outcome="success", metadata={"scope": selected.value, "category": category})
        return self.get(memory_id)

    def list_for_agent(self, agent_id: str, *, assigned_project_ids: set[str] | None = None,
                       limit: int = 200, search: str = "", scope_filter: str | None = None,
                       category: str | None = None, include_archived: bool = False) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("Memory limit must be between 1 and 500.")
        if agent_id != "user" and agent_id not in {
            "maximus", "falcon", "blaze", "ares", "titan", "axel", "hunter", "nolan", "orion"
        }:
            raise ValueError("Unknown memory reader identity.")
        if scope_filter is not None:
            MemoryScope(scope_filter)
        if category is not None:
            self._validate_category(category)
        query = search.strip().casefold()
        if len(query) > 200:
            raise ValueError("Memory search text is limited to 200 characters.")
        projects = assigned_project_ids or set()
        now = datetime.now(timezone.utc)
        with get_connection() as connection:
            rows = connection.execute(
                """SELECT * FROM memory_entries
                   WHERE (? = 1 OR archived_at IS NULL)
                   ORDER BY updated_at DESC LIMIT 1000""",
                (1 if include_archived and agent_id == "user" else 0,),
            ).fetchall()
        visible = []
        for row in rows:
            scope = MemoryScope(row["scope"])
            allowed = (
                agent_id == "user"
                or (scope == MemoryScope.USER and agent_id in {"maximus", "falcon"})
                or (scope == MemoryScope.AGENT_PRIVATE and row["owner_agent_id"] == agent_id)
                or scope == MemoryScope.TEAM_SHARED
                or (scope == MemoryScope.PROJECT and row["project_id"] in projects)
                or scope == MemoryScope.KNOWLEDGE
            )
            if not allowed:
                continue
            sensitivity = row["sensitivity"] if "sensitivity" in row.keys() else "normal"
            if sensitivity == "restricted" and agent_id != "user":
                continue
            if sensitivity == "sensitive" and agent_id not in {"user", "maximus"}:
                continue
            expiry = row["expires_at"] if "expires_at" in row.keys() else None
            if expiry:
                try:
                    if datetime.fromisoformat(expiry.replace("Z", "+00:00")) <= now:
                        continue
                except ValueError:
                    continue
            if scope_filter and scope.value != scope_filter:
                continue
            if category and row["category"] != category:
                continue
            if query and query not in (row["content"] + " " + row["category"] + " " + row["source_ref"]).casefold():
                continue
            visible.append(dict(row))
            if len(visible) >= limit:
                break
        return visible

    def get(self, memory_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM memory_entries WHERE id=?", (memory_id,)).fetchone()
        if row is None:
            raise KeyError("Memory entry not found.")
        return dict(row)

    def list_versions(self, memory_id: str, *, actor_agent_id: str = "user",
                      assigned_project_ids: set[str] | None = None, limit: int = 50) -> list[dict]:
        if not 1 <= limit <= 100:
            raise ValueError("Memory revision limit must be between 1 and 100.")
        try:
            current = self.get(memory_id)
        except KeyError:
            if actor_agent_id != "user":
                raise PermissionError("Only the local owner may review revisions of a deleted memory entry.")
        else:
            self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                                 current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        with get_connection() as connection:
            rows = connection.execute(
                """SELECT version,snapshot_json,created_at,created_by,change_type
                   FROM memory_entry_versions WHERE memory_id=?
                   ORDER BY version DESC LIMIT ?""",
                (memory_id, limit),
            ).fetchall()
        versions = []
        for row in rows:
            try:
                snapshot = json.loads(row["snapshot_json"])
            except (TypeError, ValueError):
                snapshot = {"error": "Revision snapshot is malformed."}
            versions.append({
                "memory_id": memory_id, "version": row["version"], "snapshot": snapshot,
                "created_at": row["created_at"], "created_by": row["created_by"],
                "change_type": row["change_type"],
            })
        return versions


    def update(self, memory_id: str, content: str, *, actor_agent_id: str,
               category: str | None = None, confidence: float | None = None,
               sensitivity: str | None = None, expires_at: str | None = None,
               assigned_project_ids: set[str] | None = None,
               expected_version: int | None = None) -> dict:
        value = content.strip()
        self._reject_secrets(value)
        if not value or len(value) > 12000:
            raise ValueError("Memory content must contain 1-12000 characters.")
        current = self.get(memory_id)
        if expected_version is not None and expected_version != current["version"]:
            raise RuntimeError("Memory entry changed since it was opened; refresh before editing.")
        self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                             current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        selected_category = category or current["category"]
        self._validate_category(selected_category)
        selected_confidence = current.get("confidence", 1.0) if confidence is None else confidence
        selected_sensitivity = current.get("sensitivity", "normal") if sensitivity is None else sensitivity
        selected_expiry = current.get("expires_at") if expires_at is None else expires_at
        confidence_value, sensitivity_value, expiry_value = self._validate_metadata(
            selected_confidence, selected_sensitivity, selected_expiry
        )
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO memory_entry_versions
                   (memory_id,version,snapshot_json,created_at,created_by,change_type)
                   VALUES(?,?,?,?,?,?)""",
                (memory_id, current["version"], json.dumps(current, ensure_ascii=False, default=str),
                 datetime.now(timezone.utc).isoformat(), actor_agent_id, "before_update"),
            )
            cursor = connection.execute(
                """UPDATE memory_entries SET content=?, category=?, confidence=?, sensitivity=?,
                   expires_at=?, version=version+1, updated_at=datetime('now')
                   WHERE id=? AND archived_at IS NULL AND version=?""",
                (value, selected_category, confidence_value, sensitivity_value, expiry_value,
                 memory_id, current["version"]),
            )
        if cursor.rowcount != 1:
            raise RuntimeError("Archived memory must be restored before editing.")
        record_audit_event("memory_updated", actor=actor_agent_id, target=memory_id,
                           outcome="success", metadata={"category": selected_category})
        return self.get(memory_id)

    def archive(self, memory_id: str, *, actor_agent_id: str,
                assigned_project_ids: set[str] | None = None) -> dict:
        current = self.get(memory_id)
        self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                             current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        if current.get("archived_at"):
            raise RuntimeError("Memory entry is already archived.")
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO memory_entry_versions
                   (memory_id,version,snapshot_json,created_at,created_by,change_type)
                   VALUES(?,?,?,?,?,?)""",
                (memory_id, current["version"], json.dumps(current, ensure_ascii=False, default=str),
                 datetime.now(timezone.utc).isoformat(), actor_agent_id, "before_archive"),
            )
            connection.execute(
                "UPDATE memory_entries SET archived_at=datetime('now'), version=version+1, updated_at=datetime('now') WHERE id=? AND archived_at IS NULL",
                (memory_id,),
            )
        record_audit_event("memory_archived", actor=actor_agent_id, target=memory_id, outcome="success")
        return self.get(memory_id)

    def restore(self, memory_id: str, *, actor_agent_id: str,
                assigned_project_ids: set[str] | None = None) -> dict:
        current = self.get(memory_id)
        self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                             current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        if not current.get("archived_at"):
            raise RuntimeError("Memory entry is not archived.")
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO memory_entry_versions
                   (memory_id,version,snapshot_json,created_at,created_by,change_type)
                   VALUES(?,?,?,?,?,?)""",
                (memory_id, current["version"], json.dumps(current, ensure_ascii=False, default=str),
                 datetime.now(timezone.utc).isoformat(), actor_agent_id, "before_restore"),
            )
            connection.execute(
                "UPDATE memory_entries SET archived_at=NULL, version=version+1, updated_at=datetime('now') WHERE id=? AND archived_at IS NOT NULL",
                (memory_id,),
            )
        record_audit_event("memory_restored", actor=actor_agent_id, target=memory_id, outcome="success")
        return self.get(memory_id)

    def delete(self, memory_id: str, *, actor_agent_id: str,
               assigned_project_ids: set[str] | None = None) -> bool:
        current = self.get(memory_id)
        self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                             current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO memory_entry_versions
                   (memory_id,version,snapshot_json,created_at,created_by,change_type)
                   VALUES(?,?,?,?,?,?)""",
                (memory_id, current["version"], json.dumps(current, ensure_ascii=False, default=str),
                 datetime.now(timezone.utc).isoformat(), actor_agent_id, "before_delete"),
            )
            connection.execute("DELETE FROM memory_entries WHERE id=?", (memory_id,))
        record_audit_event("memory_deleted", actor=actor_agent_id, target=memory_id, outcome="success")
        return True

    @staticmethod
    def _validate_metadata(confidence: float, sensitivity: str, expires_at: str | None):
        try:
            score = float(confidence)
        except (TypeError, ValueError) as exc:
            raise ValueError("Memory confidence must be a number between 0 and 1.") from exc
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Memory confidence must be a number between 0 and 1.")
        if sensitivity not in {"normal", "sensitive", "restricted"}:
            raise ValueError("Unsupported memory sensitivity.")
        expiry_value = None
        if expires_at:
            try:
                parsed = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("Memory expiry must be an ISO-8601 timestamp.") from exc
            if parsed.tzinfo is None:
                raise ValueError("Memory expiry must include a timezone.")
            expiry_value = parsed.astimezone(timezone.utc).isoformat()
        return score, sensitivity, expiry_value

    @staticmethod
    def _validate_category(category: str) -> None:
        if category not in VALID_CATEGORIES:
            raise ValueError("Unsupported memory category.")

    @staticmethod
    def _reject_secrets(content: str) -> None:
        lowered = content.casefold()
        markers = ("api_key", "password:", "password=", "secret:", "secret=",
                   "-----begin private key-----", "access_token", "refresh_token", "otp:")
        if any(marker in lowered for marker in markers):
            raise ValueError("Credentials, tokens and secrets must never be saved as memory.")

    @staticmethod
    def _validate_write(scope: MemoryScope, actor: str, owner: str,
                        project_id: str, assigned_projects: set[str]) -> None:
        if actor == "user":
            return
        if scope == MemoryScope.USER and actor != "maximus":
            raise PermissionError("Only MAXIMUS may write user memory.")
        if scope == MemoryScope.AGENT_PRIVATE and actor != owner:
            raise PermissionError("An agent may write only its own private memory.")
        if scope == MemoryScope.TEAM_SHARED and actor not in {"maximus", "falcon"}:
            raise PermissionError("Only MAXIMUS or FALCON may write shared team memory.")
        if scope == MemoryScope.PROJECT and project_id not in assigned_projects:
            raise PermissionError("Agent is not assigned to this project.")
