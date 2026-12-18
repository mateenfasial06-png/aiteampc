from __future__ import annotations

from core.memory.context import (
    maximus_memory_context,
    planning_memory_context,
    planning_project_memory_context,
    specialist_memory_context,
)
from core.memory.store import MemoryStore
from core.projects.store import ProjectStore


def test_maximus_ranks_relevant_owner_and_shared_memories_first(monkeypatch):
    rows = [
        {"scope": "user", "category": "preference", "source_type": "user",
         "content": "Always keep answers concise."},
        {"scope": "team_shared", "category": "project", "source_type": "task",
         "content": "Daraz store listing SEO title and product image audit."},
        {"scope": "agent_private", "owner_agent_id": "falcon", "category": "fact",
         "source_type": "agent", "content": "Daraz private routing note."},
        {"scope": "knowledge", "category": "reference", "source_type": "document",
         "content": "General marketplace reference."},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = maximus_memory_context("Find Daraz store listing SEO issues")

    assert context.index("Daraz store listing SEO") < context.index("Always keep answers concise.")
    assert "Daraz private routing note." not in context


def test_falcon_retrieval_ranks_query_matches_without_exposing_agent_private(monkeypatch):
    rows = [
        {"scope": "knowledge", "category": "reference", "source_type": "document",
         "content": "General web development checklist."},
        {"scope": "user", "category": "goal", "source_type": "user",
         "content": "Find remote .NET developer clients for our agency."},
        {"scope": "agent_private", "owner_agent_id": "falcon", "category": "fact",
         "source_type": "agent", "content": "Private orchestration note."},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = planning_memory_context("Find remote .NET developer clients")

    assert context.index("remote .NET developer clients") < context.index("General web development")
    assert "Private orchestration note." not in context


def test_project_memory_relevance_is_limited_to_selected_project(monkeypatch):
    rows = [
        {"scope": "project", "project_id": "p1", "category": "fact",
         "source_type": "user", "content": "Daraz listing SEO audit process."},
        {"scope": "project", "project_id": "p1", "category": "fact",
         "source_type": "user", "content": "Website landing page color preference."},
        {"scope": "project", "project_id": "p2", "category": "fact",
         "source_type": "user", "content": "Daraz account private notes."},
    ]
    monkeypatch.setattr(ProjectStore, "get", lambda self, project_id: {"id": project_id})
    monkeypatch.setattr(MemoryStore, "list_for_agent", lambda self, agent_id, **kwargs: rows)

    context = planning_project_memory_context("p1", "Daraz SEO")

    assert context.index("Daraz listing SEO") < context.index("Website landing page")
    assert "Daraz account private notes." not in context


def test_specialist_query_ranking_keeps_private_scope_isolated(monkeypatch):
    rows = [
        {"scope": "team_shared", "category": "fact", "source_type": "user",
         "content": "General design system notes."},
        {"scope": "agent_private", "owner_agent_id": "axel", "category": "fact",
         "source_type": "agent", "content": "AXEL Python implementation note."},
        {"scope": "agent_private", "owner_agent_id": "hunter", "category": "fact",
         "source_type": "agent", "content": "HUNTER Python sales note."},
    ]
    monkeypatch.setattr(MemoryStore, "list_for_agent",
                        lambda self, agent_id, **kwargs: [row for row in rows
                                                          if row.get("scope") != "agent_private"
                                                          or row.get("owner_agent_id") == agent_id])

    context = specialist_memory_context("axel", query="Python implementation")

    assert "AXEL Python implementation note." in context
    assert "HUNTER Python sales note." not in context
    assert context.index("AXEL Python implementation note.") < context.index("General design system")
