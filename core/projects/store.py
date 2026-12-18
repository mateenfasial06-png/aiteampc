"""SQLite-backed project registry and explicit agent assignments."""
from __future__ import annotations

from uuid import uuid4

from core.agents.catalog import load_catalog

try:
    from app.database import get_connection
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection


def _normalize_agents(agent_ids: list[str] | set[str]) -> list[str]:
    values = sorted(set(agent_ids))
    known = set(load_catalog())
    if any(not isinstance(agent_id, str) or agent_id not in known for agent_id in values):
        raise ValueError("Project assignments must use registered AI Army agent IDs.")
    if len(values) > 9:
        raise ValueError("A project cannot assign more than nine agents.")
    return values


class ProjectStore:
    def create(self, *, name: str, description: str = "", assigned_agents: list[str] | None = None) -> dict:
        clean_name = name.strip()
        clean_description = description.strip()
        if not clean_name or len(clean_name) > 120:
            raise ValueError("Project name must contain 1-120 characters.")
        if len(clean_description) > 2000:
            raise ValueError("Project description cannot exceed 2,000 characters.")
        agents = _normalize_agents(assigned_agents or [])
        project_id = str(uuid4())
        with get_connection() as connection:
            connection.execute(
                """INSERT INTO projects(id,name,description,status,created_at,updated_at)
                   VALUES(?,?,?,'active',datetime('now'),datetime('now'))""",
                (project_id, clean_name, clean_description),
            )
            connection.executemany(
                "INSERT INTO project_agent_assignments(project_id,agent_id,assigned_at) VALUES(?,?,datetime('now'))",
                [(project_id, agent_id) for agent_id in agents],
            )
        return self.get(project_id)

    def list(self) -> list[dict]:
        with get_connection() as connection:
            rows = connection.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [self._serialize(row) for row in rows]

    def get(self, project_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
            if row is None:
                raise KeyError("Project not found.")
            assignments = connection.execute(
                "SELECT agent_id FROM project_agent_assignments WHERE project_id=? ORDER BY agent_id",
                (project_id,),
            ).fetchall()
        result = dict(row)
        result["assigned_agents"] = [item["agent_id"] for item in assignments]
        return result

    def set_assignments(self, project_id: str, agent_ids: list[str]) -> dict:
        agents = _normalize_agents(agent_ids)
        with get_connection() as connection:
            exists = connection.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone()
            if not exists:
                raise KeyError("Project not found.")
            connection.execute("DELETE FROM project_agent_assignments WHERE project_id=?", (project_id,))
            connection.executemany(
                "INSERT INTO project_agent_assignments(project_id,agent_id,assigned_at) VALUES(?,?,datetime('now'))",
                [(project_id, agent_id) for agent_id in agents],
            )
            connection.execute("UPDATE projects SET updated_at=datetime('now') WHERE id=?", (project_id,))
        return self.get(project_id)

    def set_status(self, project_id: str, status: str) -> dict:
        if status not in {"active", "archived"}:
            raise ValueError("Project status must be active or archived.")
        with get_connection() as connection:
            cursor = connection.execute(
                "UPDATE projects SET status=?, updated_at=datetime('now') WHERE id=?",
                (status, project_id),
            )
            if cursor.rowcount == 0:
                raise KeyError("Project not found.")
        return self.get(project_id)

    def bind_workspace(self, project_id: str, workspace_path: str) -> dict:
        clean_path = workspace_path.strip()
        if not clean_path or len(clean_path) > 1000:
            raise ValueError("Select a valid local workspace folder first.")
        with get_connection() as connection:
            cursor = connection.execute(
                "UPDATE projects SET workspace_path=?, updated_at=datetime('now') WHERE id=?",
                (clean_path, project_id),
            )
            if cursor.rowcount == 0:
                raise KeyError("Project not found.")
        return self.get(project_id)

    def unbind_workspace(self, project_id: str) -> dict:
        with get_connection() as connection:
            cursor = connection.execute(
                "UPDATE projects SET workspace_path=NULL, updated_at=datetime('now') WHERE id=?",
                (project_id,),
            )
            if cursor.rowcount == 0:
                raise KeyError("Project not found.")
        return self.get(project_id)

    def validate_agents_assigned(self, project_id: str, agent_ids: set[str]) -> None:
        project = self.get(project_id)
        missing = sorted(agent_ids - set(project["assigned_agents"]))
        if missing:
            raise ValueError("Project assignment changed; unassigned agents: " + ", ".join(missing))

    def assigned_project_ids(self, agent_id: str) -> set[str]:
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT project_id FROM project_agent_assignments WHERE agent_id=?",
                (agent_id,),
            ).fetchall()
        return {row["project_id"] for row in rows}

    @staticmethod
    def _serialize(row) -> dict:
        result = dict(row)
        with get_connection() as connection:
            assignments = connection.execute(
                "SELECT agent_id FROM project_agent_assignments WHERE project_id=? ORDER BY agent_id",
                (row["id"],),
            ).fetchall()
        result["assigned_agents"] = [item["agent_id"] for item in assignments]
        return result
