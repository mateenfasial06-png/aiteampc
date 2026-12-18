"""SQLite-backed scoped memory store with provenance, expiry and revision history."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from core.memory.scopes import MemoryScope

try:
    from app.database import get_connection
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection


ALLOWED_CATEGORIES = {
    "user", "agent_private", "team_shared", "project", "knowledge",
    "activity", "finance_trading", "feedback", "preference", "goal", "fact",
}
ALLOWED_SENSITIVITY = {"normal", "personal", "restricted"}


def _normalize_expiry(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("Expiry must be an ISO date or datetime.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Expiry must be an ISO date or datetime.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


class MemoryStore:
    def create(self, *, scope: str, content: str, actor_agent_id: str,
               owner_agent_id: str = "", project_id: str = "", category: str = "fact",
               source_type: str = "user", source_ref: str = "",
               confidence: float | None = None, expires_at: str | None = None,
               sensitivity: str = "normal",
               assigned_project_ids: set[str] | None = None) -> dict:
        selected = MemoryScope(scope)
        if selected != MemoryScope.AGENT_PRIVATE:
            owner_agent_id = ""
        if selected != MemoryScope.PROJECT:
            project_id = ""
        self._validate_write(selected, actor_agent_id, owner_agent_id, project_id, assigned_project_ids or set())
        value = content.strip()
        self._reject_secrets(value)
        if not value or len(value) > 12000:
            raise ValueError("Memory content must contain 1-12000 characters.")
        if selected == MemoryScope.AGENT_PRIVATE and not owner_agent_id:
            raise ValueError("Agent-private memory requires an owner agent.")
        if selected == MemoryScope.AGENT_PRIVATE:
            from core.agents.catalog import load_catalog
            if owner_agent_id not in load_catalog():
                raise ValueError("Agent-private memory owner must be a registered agent.")
        if selected == MemoryScope.PROJECT and not project_id:
            raise ValueError("Project memory requires a project ID.")
        if selected == MemoryScope.PROJECT:
            try:
                from core.projects.store import ProjectStore
                ProjectStore().get(project_id)
            except KeyError as exc:
                raise ValueError("Project memory must reference an existing project.") from exc
        if category not in ALLOWED_CATEGORIES:
            raise ValueError("Memory category is not registered.")
        if len(source_ref) > 1000 or len(category) > 80 or len(source_type) > 80:
            raise ValueError("Memory metadata exceeds its size limit.")
        self._reject_secrets(source_ref)
        if confidence is not None and (isinstance(confidence, bool) or not 0 <= confidence <= 1):
            raise ValueError("Confidence must be between 0 and 1.")
        if sensitivity not in ALLOWED_SENSITIVITY:
            raise ValueError("Memory sensitivity is not registered.")
        expiry = _normalize_expiry(expires_at)
        memory_id = str(uuid4())
        with get_connection() as connection:
            connection.execute(
                """INSERT INTO memory_entries
                   (id, scope, owner_agent_id, project_id, content, category, source_type, source_ref,
                    version, confidence, expires_at, sensitivity, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, datetime('now'), datetime('now'))""",
                (memory_id, selected.value, owner_agent_id, project_id, value, category, source_type,
                 source_ref, confidence, expiry, sensitivity),
            )
            connection.execute(
                """INSERT INTO memory_versions
                   (memory_id, version, scope, owner_agent_id, project_id, content, category,
                    source_type, source_ref, confidence, expires_at, sensitivity, created_at)
                   SELECT id, version, scope, owner_agent_id, project_id, content, category,
                          source_type, source_ref, confidence, expires_at, sensitivity, updated_at
                   FROM memory_entries WHERE id=?""", (memory_id,)
            )
        return self.get(memory_id)

    def list_for_agent(self, agent_id: str, *, assigned_project_ids: set[str] | None = None,
                       limit: int = 200, include_expired: bool = True) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("Memory limit must be between 1 and 500.")
        projects = assigned_project_ids or set()
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM memory_entries ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        visible = []
        now = datetime.now(timezone.utc)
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
            expiry = row["expires_at"] if "expires_at" in row.keys() else None
            if not include_expired and expiry:
                try:
                    if datetime.fromisoformat(expiry.replace("Z", "+00:00")) <= now:
                        continue
                except ValueError:
                    continue
            if allowed:
                visible.append(dict(row))
        return visible

    def get(self, memory_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM memory_entries WHERE id=?", (memory_id,)).fetchone()
        if row is None:
            raise KeyError("Memory entry not found.")
        return dict(row)

    def history(self, memory_id: str, *, limit: int = 50) -> list[dict]:
        if not 1 <= limit <= 100:
            raise ValueError("Memory history limit must be between 1 and 100.")
        self.get(memory_id)
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM memory_versions WHERE memory_id=? ORDER BY version DESC LIMIT ?",
                (memory_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def update(self, memory_id: str, content: str, *, actor_agent_id: str,
               assigned_project_ids: set[str] | None = None,
               confidence: float | None = None, expires_at: str | None = None,
               source_type: str | None = None, source_ref: str | None = None,
               sensitivity: str | None = None) -> dict:
        value = content.strip()
        self._reject_secrets(value)
        if not value or len(value) > 12000:
            raise ValueError("Memory content must contain 1-12000 characters.")
        current = self.get(memory_id)
        self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                             current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        if confidence is not None and (isinstance(confidence, bool) or not 0 <= confidence <= 1):
            raise ValueError("Confidence must be between 0 and 1.")
        if sensitivity is not None and sensitivity not in ALLOWED_SENSITIVITY:
            raise ValueError("Memory sensitivity is not registered.")
        if source_type is not None and len(source_type) > 80:
            raise ValueError("Source type exceeds its size limit.")
        if source_ref is not None and len(source_ref) > 1000:
            raise ValueError("Source reference exceeds its size limit.")
        expiry = _normalize_expiry(expires_at) if expires_at is not None else current.get("expires_at")
        next_confidence = confidence if confidence is not None else current.get("confidence")
        next_source_type = source_type if source_type is not None else current["source_type"]
        next_source_ref = source_ref if source_ref is not None else current["source_ref"]
        next_sensitivity = sensitivity if sensitivity is not None else current.get("sensitivity", "normal")
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO memory_versions
                   (memory_id, version, scope, owner_agent_id, project_id, content, category,
                    source_type, source_ref, confidence, expires_at, sensitivity, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (memory_id, current["version"], current["scope"], current["owner_agent_id"],
                 current["project_id"], current["content"], current["category"], current["source_type"],
                 current["source_ref"], current.get("confidence"), current.get("expires_at"),
                 current.get("sensitivity", "normal"), current["updated_at"]),
            )
            connection.execute(
                """UPDATE memory_entries SET content=?, confidence=?, expires_at=?, source_type=?,
                   source_ref=?, sensitivity=?, version=version+1, updated_at=datetime('now') WHERE id=?""",
                (value, next_confidence, expiry, next_source_type, next_source_ref, next_sensitivity, memory_id),
            )
            connection.execute(
                """INSERT OR REPLACE INTO memory_versions
                   (memory_id, version, scope, owner_agent_id, project_id, content, category,
                    source_type, source_ref, confidence, expires_at, sensitivity, created_at)
                   SELECT id, version, scope, owner_agent_id, project_id, content, category,
                          source_type, source_ref, confidence, expires_at, sensitivity, updated_at
                   FROM memory_entries WHERE id=?""", (memory_id,)
            )
        return self.get(memory_id)

    def delete(self, memory_id: str, *, actor_agent_id: str,
               assigned_project_ids: set[str] | None = None) -> bool:
        current = self.get(memory_id)
        self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                             current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        with get_connection() as connection:
            connection.execute("DELETE FROM memory_entries WHERE id=?", (memory_id,))
        return True

    @staticmethod
    def _reject_secrets(content: str) -> None:
        lowered = content.lower()
        markers = ("api_key", "password:", "secret:", "-----begin private key-----",
                   "access_token", "refresh_token", "otp:")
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
