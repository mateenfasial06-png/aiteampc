from __future__ import annotations

from core.memory.context import planning_memory_context, specialist_memory_context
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
