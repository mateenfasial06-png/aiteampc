from __future__ import annotations

import json

import pytest

from core.memory.context import maximus_feedback_context
from core.memory.store import MemoryStore
import app.orchestration as orchestration


def test_maximus_feedback_context_uses_only_explicit_owner_plan_feedback(monkeypatch):
    rows = [
        {"id": "f1", "scope": "user", "category": "feedback", "source_type": "plan_feedback",
         "content": "Keep future project plans concise and research-first.", "sensitivity": "normal"},
        {"id": "f2", "scope": "user", "category": "feedback", "source_type": "plan_feedback",
         "content": "Use concise Roman English summaries.", "sensitivity": "normal"},
        {"id": "private", "scope": "agent_private", "owner_agent_id": "maximus",
         "category": "feedback", "source_type": "plan_feedback", "content": "Private note."},
        {"id": "shared", "scope": "team_shared", "category": "feedback",
         "source_type": "plan_feedback", "content": "Team note."},
        {"id": "inferred", "scope": "user", "category": "feedback",
         "source_type": "auto_inferred", "content": "Inferred preference."},
        {"id": "restricted", "scope": "user", "category": "feedback",
         "source_type": "plan_feedback", "content": "Restricted note.", "sensitivity": "restricted"},
    ]
    calls = {}

    def fake_list(self, agent_id, **kwargs):
        calls["agent_id"] = agent_id
        calls.update(kwargs)
        return rows

    monkeypatch.setattr(MemoryStore, "list_for_agent", fake_list)

    result = maximus_feedback_context("project plan")

    assert calls["agent_id"] == "maximus"
    assert calls["include_expired"] is False
    assert "Keep future project plans concise" in result
    assert "Private note" not in result
    assert "Team note" not in result
    assert "Inferred preference" not in result
    assert "Restricted note" not in result


def test_falcon_plan_respects_enabled_agent_allowlist_before_provider_call(monkeypatch):
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: pytest.fail("Disabled specialist must be filtered before provider call."),
    )
    monkeypatch.setattr(orchestration, "planning_memory_context", lambda query="": "")
    with pytest.raises(ValueError, match="No enabled agents"):
        orchestration.generate_plan(
            "groq", 1, "test-model", "Review code.",
            enabled_agent_ids={"maximus", "falcon"},
        )


def test_falcon_plan_prompt_uses_owner_language_and_response_style(monkeypatch):
    captured = {}

    def fake_completion(*args, **kwargs):
        captured["prompt"] = args[3]
        return json.dumps({"steps": [
            {"title": "Code review", "agent_id": "axel", "objective": "Inspect source files."}
        ]})

    monkeypatch.setattr(orchestration, "chat_completion", fake_completion)
    monkeypatch.setattr(orchestration, "planning_memory_context", lambda query="": "")

    plan = orchestration.generate_plan(
        "groq", 1, "test-model", "Review code.",
        enabled_agent_ids={"maximus", "falcon", "axel"},
        owner_profile={"language": "roman_urdu", "response_style": "concise_stepwise"},
    )

    assert plan[0]["agent_id"] == "axel"
    assert "Roman Urdu / Roman English" in captured["prompt"]
    assert "concise, practical and stepwise" in captured["prompt"]


def test_falcon_plan_rejects_model_assignment_to_disabled_agent(monkeypatch):
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: json.dumps({"steps": [
            {"title": "Research", "agent_id": "ares", "objective": "Research the topic."}
        ]}),
    )
    monkeypatch.setattr(orchestration, "planning_memory_context", lambda query="": "")
    with pytest.raises(ValueError, match="unknown or unroutable"):
        orchestration.generate_plan(
            "groq", 1, "test-model", "Research.",
            enabled_agent_ids={"maximus", "falcon", "axel"},
        )
