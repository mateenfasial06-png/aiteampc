"""SQLite-backed scoped memory store with explicit role visibility."""
from __future__ import annotations
from uuid import uuid4

from core.memory.scopes import MemoryScope

try:
    from app.database import get_connection
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection


class MemoryStore:
    def create(self, *, scope: str, content: str, actor_agent_id: str,
               owner_agent_id: str = "", project_id: str = "", category: str = "fact",
               source_type: str = "user", source_ref: str = "",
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
        allowed_categories = {
            "user", "agent_private", "team_shared", "project", "knowledge",
            "activity", "finance_trading", "feedback", "preference", "goal", "fact",
        }
        if category not in allowed_categories:
            raise ValueError("Memory category is not registered.")
        if len(source_ref) > 1000 or len(category) > 80 or len(source_type) > 80:
            raise ValueError("Memory metadata exceeds its size limit.")
        memory_id = str(uuid4())
        with get_connection() as connection:
            connection.execute(
                """INSERT INTO memory_entries
                   (id, scope, owner_agent_id, project_id, content, category, source_type, source_ref, version, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'))""",
                (memory_id, selected.value, owner_agent_id, project_id, value, category, source_type, source_ref),
            )
        return self.get(memory_id)

    def list_for_agent(self, agent_id: str, *, assigned_project_ids: set[str] | None = None,
                       limit: int = 200) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("Memory limit must be between 1 and 500.")
        projects = assigned_project_ids or set()
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM memory_entries ORDER BY updated_at DESC LIMIT ?", (limit,)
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
            if allowed:
                visible.append(dict(row))
        return visible

    def get(self, memory_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM memory_entries WHERE id=?", (memory_id,)).fetchone()
        if row is None:
            raise KeyError("Memory entry not found.")
        return dict(row)

    def update(self, memory_id: str, content: str, *, actor_agent_id: str,
               assigned_project_ids: set[str] | None = None) -> dict:
        value = content.strip()
        self._reject_secrets(value)
        if not value or len(value) > 12000:
            raise ValueError("Memory content must contain 1-12000 characters.")
        current = self.get(memory_id)
        self._validate_write(MemoryScope(current["scope"]), actor_agent_id,
                             current["owner_agent_id"], current["project_id"], assigned_project_ids or set())
        with get_connection() as connection:
            connection.execute(
                "UPDATE memory_entries SET content=?, version=version+1, updated_at=datetime('now') WHERE id=?",
                (value, memory_id),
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
