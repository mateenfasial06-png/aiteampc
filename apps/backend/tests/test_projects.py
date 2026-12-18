from __future__ import annotations

from functools import partial

import pytest

import app.database as database
import core.projects.store as project_module
import core.memory.store as memory_module
from core.projects.store import ProjectStore
from core.memory.store import MemoryStore


def _use_database(monkeypatch, path):
    database.initialize_database(path)
    connection_factory = partial(database.get_connection, path)
    monkeypatch.setattr(project_module, "get_connection", connection_factory)
    monkeypatch.setattr(memory_module, "get_connection", connection_factory)


def test_project_registry_persists_assignments_and_validates_agents(tmp_path, monkeypatch):
    _use_database(monkeypatch, tmp_path / "projects.sqlite3")
    projects = ProjectStore()

    project = projects.create(
        name="AI Army",
        description="Desktop agent workspace",
        assigned_agents=["axel", "falcon"],
    )

    assert project["name"] == "AI Army"
    assert project["assigned_agents"] == ["axel", "falcon"]
    assert projects.assigned_project_ids("axel") == {project["id"]}
    projects.validate_agents_assigned(project["id"], {"axel", "falcon"})

    updated = projects.set_assignments(project["id"], ["hunter"])
    assert updated["assigned_agents"] == ["hunter"]
    with pytest.raises(ValueError, match="assignment changed"):
        projects.validate_agents_assigned(project["id"], {"axel"})


def test_project_memory_is_visible_only_to_assigned_agents(tmp_path, monkeypatch):
    _use_database(monkeypatch, tmp_path / "project-memory.sqlite3")
    project = ProjectStore().create(name="Private project", assigned_agents=["axel"])
    store = MemoryStore()
    entry = store.create(
        scope="project",
        project_id=project["id"],
        content="Use the existing SQLite store.",
        actor_agent_id="user",
        category="project",
    )

    assert entry["project_id"] == project["id"]
    assert entry in store.list_for_agent("axel", assigned_project_ids={project["id"]})
    assert entry not in store.list_for_agent("hunter", assigned_project_ids=set())


def test_project_memory_rejects_unknown_project(tmp_path, monkeypatch):
    _use_database(monkeypatch, tmp_path / "invalid-project.sqlite3")
    with pytest.raises(ValueError, match="existing project"):
        MemoryStore().create(
            scope="project",
            project_id="missing-project",
            content="This must not be orphaned.",
            actor_agent_id="user",
        )



def test_project_archive_and_restore_preserve_memory_and_assignments(tmp_path, monkeypatch):
    _use_database(monkeypatch, tmp_path / "project-lifecycle.sqlite3")
    projects = ProjectStore()
    project = projects.create(name="Release project", assigned_agents=["axel"])
    memory = MemoryStore().create(
        scope="project", project_id=project["id"], content="Release checklist",
        actor_agent_id="user", category="project",
    )

    archived = projects.set_status(project["id"], "archived")
    assert archived["status"] == "archived"
    assert archived["assigned_agents"] == ["axel"]
    assert MemoryStore().get(memory["id"])["content"] == "Release checklist"

    restored = projects.set_status(project["id"], "active")
    assert restored["status"] == "active"
    assert restored["assigned_agents"] == ["axel"]


def test_project_workspace_binding_persists_and_can_be_cleared(tmp_path, monkeypatch):
    _use_database(monkeypatch, tmp_path / "project-workspace.sqlite3")
    projects = ProjectStore()
    project = projects.create(name="Bound workspace")

    bound = projects.bind_workspace(project["id"], str(tmp_path))
    assert bound["workspace_path"] == str(tmp_path)
    assert projects.get(project["id"])["workspace_path"] == str(tmp_path)

    cleared = projects.unbind_workspace(project["id"])
    assert cleared["workspace_path"] is None
