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
])
def test_falcon_rejects_malformed_or_unsafe_plan_output(monkeypatch, raw):
    monkeypatch.setattr(orchestration, "chat_completion", lambda *args, **kwargs: raw)
    with pytest.raises(ValueError):
        orchestration.generate_plan("groq", 1, "test-model", "Do safe work.")
