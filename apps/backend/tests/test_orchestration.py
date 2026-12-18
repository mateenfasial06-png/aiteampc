from __future__ import annotations

import json

import pytest

import app.orchestration as orchestration


def test_falcon_plan_parses_and_validates_registered_agent_ids(monkeypatch):
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: json.dumps({"steps": [
            {"title": "Inspect code", "agent_id": "axel", "objective": "Review source files."}
        ]}),
    )
    plan = orchestration.generate_plan("groq", 1, "test-model", "Review my code.")
    assert plan == [{
        "title": "Inspect code", "agent_id": "axel", "objective": "Review source files."
    }]


@pytest.mark.parametrize("raw", [
    "not json",
    '{"steps":[]}',
    '{"steps":[{"title":"bad","agent_id":"root","objective":"invalid"}]}',
    json.dumps({"steps": [
        {"title": f"Step {i}", "agent_id": "axel", "objective": "Review"}
        for i in range(9)
    ]}),
    '{"steps":[{"title":"   ","agent_id":"axel","objective":"Review"}]}',
    '{"steps":[{"title":"Review","agent_id":"axel","objective":"Review","unexpected":"field"}]}',
])
def test_falcon_rejects_malformed_or_unsafe_plan_output(monkeypatch, raw):
    monkeypatch.setattr(orchestration, "chat_completion", lambda *args, **kwargs: raw)
    with pytest.raises(ValueError):
        orchestration.generate_plan("groq", 1, "test-model", "Do safe work.")



def test_falcon_plan_rejects_duplicate_titles(monkeypatch):
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: json.dumps({"steps": [
            {"title": "Review code", "agent_id": "axel", "objective": "Inspect source."},
            {"title": "review CODE", "agent_id": "ares", "objective": "Check references."},
        ]}),
    )
    with pytest.raises(ValueError, match="duplicate step titles"):
        orchestration.generate_plan("groq", 1, "test-model", "Review my project.")


def test_falcon_plan_rejects_request_over_limit(monkeypatch):
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: pytest.fail("Provider must not be called for oversized input."),
    )
    with pytest.raises(ValueError, match="1-4000"):
        orchestration.generate_plan("groq", 1, "test-model", "x" * 4001)


def test_falcon_plan_rejects_agent_without_complete_skill_pack(monkeypatch):
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: json.dumps({"steps": [
            {"title": "Inspect code", "agent_id": "axel", "objective": "Review source files."}
        ]}),
    )
    monkeypatch.setattr(
        orchestration, "get_agent_skill",
        lambda agent_id: {"skills": [], "instructions": ""},
    )
    with pytest.raises(ValueError, match="incomplete skill definition"):
        orchestration.generate_plan("groq", 1, "test-model", "Review my code.")


def test_falcon_plan_rejects_unexpected_top_level_fields(monkeypatch):
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: json.dumps({
            "steps": [{"title": "Inspect code", "agent_id": "axel", "objective": "Review source files."}],
            "notes": "unvalidated extra data",
        }),
    )
    with pytest.raises(ValueError, match="only a steps list"):
        orchestration.generate_plan("groq", 1, "test-model", "Review my code.")



def test_falcon_plan_receives_bounded_approved_memory_context(monkeypatch):
    captured = {}

    def fake_completion(*args, **kwargs):
        captured["prompt"] = args[3]
        return json.dumps({"steps": [
            {"title": "Inspect code", "agent_id": "axel", "objective": "Review source files."}
        ]})

    monkeypatch.setattr(orchestration, "planning_memory_context", lambda query="": "Existing project decision.")
    monkeypatch.setattr(orchestration, "chat_completion", fake_completion)
    plan = orchestration.generate_plan("groq", 1, "test-model", "Review my code.")

    assert plan[0]["agent_id"] == "axel"
    assert "USER-APPROVED MEMORY CONTEXT" in captured["prompt"]
    assert "Existing project decision." in captured["prompt"]



def test_falcon_project_plan_includes_project_context_and_restricts_agents(monkeypatch):
    from core.projects.store import ProjectStore

    captured = {}

    def fake_completion(*args, **kwargs):
        captured["prompt"] = args[3]
        return json.dumps({"steps": [
            {"title": "Inspect project", "agent_id": "axel", "objective": "Review project source."}
        ]})

    monkeypatch.setattr(
        ProjectStore, "get",
        lambda self, project_id: {
            "id": project_id, "name": "AI Army", "description": "Local-first agent app",
            "assigned_agents": ["axel"],
        },
    )
    monkeypatch.setattr(orchestration, "planning_memory_context", lambda query="": "")
    monkeypatch.setattr(orchestration, "planning_project_memory_context", lambda project_id, query="": "Keep the SQLite migration.")
    monkeypatch.setattr(orchestration, "chat_completion", fake_completion)

    plan = orchestration.generate_plan("groq", 1, "test-model", "Continue implementation.", "project-123")

    assert plan[0]["agent_id"] == "axel"
    assert "AI Army" in captured["prompt"]
    assert "Keep the SQLite migration." in captured["prompt"]


def test_falcon_project_plan_rejects_unassigned_specialist(monkeypatch):
    from core.projects.store import ProjectStore

    monkeypatch.setattr(
        ProjectStore, "get",
        lambda self, project_id: {
            "id": project_id, "name": "AI Army", "description": "",
            "assigned_agents": ["hunter"],
        },
    )
    monkeypatch.setattr(
        orchestration, "chat_completion",
        lambda *args, **kwargs: json.dumps({"steps": [
            {"title": "Inspect project", "agent_id": "axel", "objective": "Review project source."}
        ]}),
    )
    with pytest.raises(ValueError, match="unknown or unroutable"):
        orchestration.generate_plan("groq", 1, "test-model", "Continue implementation.", "project-123")
