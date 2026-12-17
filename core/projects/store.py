"""Local projects and explicit agent-to-project assignments."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from core.agents.catalog import get_agent_profiles

try:
    from app.database import get_connection, record_audit_event
    from app import workspace
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection, record_audit_event
    from apps.backend.app import workspace


class ProjectStore:
    def create(self, *, name: str, description: str = "", agent_ids: list[str] | None = None) -> dict:
        clean_name = name.strip()
        clean_description = description.strip()
        if not clean_name or len(clean_name) > 120:
            raise ValueError("Project name must contain 1-120 characters.")
        if len(clean_description) > 2000:
            raise ValueError("Project description is limited to 2000 characters.")
        current = workspace.current_workspace()
        if not current["selected"]:
            raise RuntimeError("Select a local workspace folder before creating a project.")
        root_path = current["workspace"]["path"]
        project_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        agents = self._validate_agents(agent_ids or [])
        with get_connection() as connection:
            connection.execute(
                "INSERT INTO projects(id,name,description,root_path,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                (project_id, clean_name, clean_description, root_path, now, now),
            )
            connection.executemany(
                "INSERT INTO project_agent_assignments(project_id,agent_id,assigned_at) VALUES(?,?,?)",
                [(project_id, agent_id, now) for agent_id in agents],
            )
        record_audit_event("project_created", actor="local_user", target=project_id,
                           outcome="success", metadata={"agent_count": len(agents)})
        return self.get(project_id)

    def list(self) -> list[dict]:
        with get_connection() as connection:
            rows = connection.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [self._attach_agents(dict(row)) for row in rows]

    def get(self, project_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        if row is None:
            raise KeyError("Project not found.")
        result = dict(row)
        current = workspace.current_workspace()
        result["workspace_available"] = bool(
            current["selected"] and current["workspace"]["path"] == result["root_path"]
        )
        return self._attach_agents(result)

    def assign_agents(self, project_id: str, agent_ids: list[str]) -> dict:
        self.get(project_id)
        agents = self._validate_agents(agent_ids)
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            connection.execute("DELETE FROM project_agent_assignments WHERE project_id=?", (project_id,))
            connection.executemany(
                "INSERT INTO project_agent_assignments(project_id,agent_id,assigned_at) VALUES(?,?,?)",
                [(project_id, agent_id, now) for agent_id in agents],
            )
            connection.execute("UPDATE projects SET updated_at=? WHERE id=?", (now, project_id))
        record_audit_event("project_agents_assigned", actor="local_user", target=project_id,
                           outcome="success", metadata={"agent_ids": agents})
        return self.get(project_id)

    def assigned_project_ids(self, agent_id: str) -> set[str]:
        if agent_id == "user":
            with get_connection() as connection:
                return {row["id"] for row in connection.execute("SELECT id FROM projects")}
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT project_id FROM project_agent_assignments WHERE agent_id=?", (agent_id,)
            ).fetchall()
        return {row["project_id"] for row in rows}

    def _attach_agents(self, project: dict) -> dict:
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT agent_id FROM project_agent_assignments WHERE project_id=? ORDER BY agent_id",
                (project["id"],),
            ).fetchall()
        project["agent_ids"] = [row["agent_id"] for row in rows]
        return project

    @staticmethod
    def _validate_agents(agent_ids: list[str]) -> list[str]:
        if not isinstance(agent_ids, list) or len(agent_ids) > 9:
            raise ValueError("A project may assign up to nine agents.")
        allowed = set(get_agent_profiles())
        selected = []
        for agent_id in agent_ids:
            if not isinstance(agent_id, str) or agent_id not in allowed:
                raise ValueError("Project assignment contains an unknown agent.")
            if agent_id not in selected:
                selected.append(agent_id)
        return selected
