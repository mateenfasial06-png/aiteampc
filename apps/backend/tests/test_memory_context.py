from __future__ import annotations

from core.memory.context import maximus_memory_context, planning_memory_context, specialist_memory_context
from core.memory.store import MemoryStore


def test_planning_context_includes_user_and_shared_but_not_private_memory(monkeypatch):
    rows = [
        {"scope": "user", "category": "preference", "source_type": "user", "content": "Use Roman English."},
        {"scope": "team_shared", "category": "fact", "source_type": "task", "content": "Approved team decision."},
        {"scope": "knowledge", "category": "reference", "source_type": "document", "content": "Verified reference."},
        {"scope": "agent_private", "category": "fact", "source_type": "task", "content": "Private note."},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = planning_memory_context()

    assert "Use Roman English." in context
    assert "Approved team decision." in context
    assert "Verified reference." in context
    assert "Private note." not in context


def test_specialists_receive_only_team_and_knowledge_memory(monkeypatch):
    rows = [
        {"scope": "user", "category": "goal", "source_type": "user", "content": "Private user goal."},
        {"scope": "team_shared", "category": "procedure", "source_type": "task", "content": "Shared procedure."},
        {"scope": "knowledge", "category": "reference", "source_type": "document", "content": "Source summary."},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = specialist_memory_context("axel")

    assert "Private user goal." not in context
    assert "Shared procedure." in context
    assert "Source summary." in context


def test_memory_context_is_bounded_to_twelve_records_and_four_thousand_chars(monkeypatch):
    rows = [
        {"scope": "team_shared", "category": "fact", "source_type": "task", "content": f"Record {index} " + ("x" * 900)}
        for index in range(20)
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = specialist_memory_context("axel")

    assert len(context) <= 4000
    assert context.count("- [") <= 12



def test_specialist_receives_project_memory_only_when_assigned(monkeypatch):
    from core.projects.store import ProjectStore

    rows = [
        {"scope": "project", "category": "project", "source_type": "user", "content": "Project-only architecture decision."},
        {"scope": "team_shared", "category": "fact", "source_type": "task", "content": "Shared team rule."},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)
    monkeypatch.setattr(ProjectStore, "assigned_project_ids", lambda self, agent_id: {"project-1"} if agent_id == "axel" else set())

    assigned = specialist_memory_context("axel", "project-1")
    unassigned = specialist_memory_context("hunter", "project-1")

    assert "Project-only architecture decision." in assigned
    assert "Project-only architecture decision." not in unassigned
    assert "Shared team rule." in assigned
    assert "Shared team rule." in unassigned



def test_specialist_can_read_only_its_own_private_memory(monkeypatch):
    rows = [
        {"scope": "agent_private", "owner_agent_id": "axel", "category": "agent_private", "source_type": "task", "content": "AXEL private procedure."},
        {"scope": "agent_private", "owner_agent_id": "hunter", "category": "agent_private", "source_type": "task", "content": "HUNTER private procedure."},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: [row for row in rows if row["owner_agent_id"] == agent_id])

    axel_context = specialist_memory_context("axel")
    hunter_context = specialist_memory_context("hunter")

    assert "AXEL private procedure." in axel_context
    assert "HUNTER private procedure." not in axel_context
    assert "HUNTER private procedure." in hunter_context
    assert "AXEL private procedure." not in hunter_context



def test_project_context_excludes_records_from_other_projects(monkeypatch):
    from core.memory.context import planning_project_memory_context
    from core.projects.store import ProjectStore

    rows = [
        {"scope": "project", "project_id": "project-1", "category": "fact", "source_type": "user", "content": "Current project decision."},
        {"scope": "project", "project_id": "project-2", "category": "fact", "source_type": "user", "content": "Other project secret."},
    ]
    monkeypatch.setattr(ProjectStore, "get", lambda self, project_id: {"id": project_id})
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = planning_project_memory_context("project-1")

    assert "Current project decision." in context
    assert "Other project secret." not in context



def test_specialist_context_excludes_restricted_memory(monkeypatch):
    rows = [
        {"scope": "team_shared", "category": "fact", "source_type": "user", "content": "Visible team rule.", "sensitivity": "normal"},
        {"scope": "team_shared", "category": "fact", "source_type": "user", "content": "Restricted secret.", "sensitivity": "restricted"},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)
    context = specialist_memory_context("axel")
    assert "Visible team rule." in context
    assert "Restricted secret." not in context



def test_maximus_receives_owner_and_own_private_memory_but_not_other_private_or_restricted(monkeypatch):
    rows = [
        {"scope": "user", "category": "preference", "source_type": "user", "content": "Reply in Roman Urdu.", "sensitivity": "normal"},
        {"scope": "agent_private", "owner_agent_id": "maximus", "category": "fact", "source_type": "agent", "content": "Owner prefers short practical plans.", "sensitivity": "personal"},
        {"scope": "agent_private", "owner_agent_id": "falcon", "category": "fact", "source_type": "agent", "content": "FALCON private note.", "sensitivity": "normal"},
        {"scope": "team_shared", "category": "fact", "source_type": "user", "content": "Approved shared decision.", "sensitivity": "normal"},
        {"scope": "knowledge", "category": "reference", "source_type": "document", "content": "Verified knowledge note.", "sensitivity": "normal"},
        {"scope": "team_shared", "category": "fact", "source_type": "user", "content": "Restricted content.", "sensitivity": "restricted"},
        {"scope": "project", "project_id": "project-9", "category": "fact", "source_type": "user", "content": "Unselected project note.", "sensitivity": "normal"},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = maximus_memory_context()

    assert "Reply in Roman Urdu." in context
    assert "Owner prefers short practical plans." in context
    assert "Approved shared decision." in context
    assert "Verified knowledge note." in context
    assert "FALCON private note." not in context
    assert "Restricted content." not in context
    assert "Unselected project note." not in context
