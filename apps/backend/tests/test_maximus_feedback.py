from __future__ import annotations

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database
from apps.backend.app.schemas import AgentPlanDecision


def _feedback_db(tmp_path, monkeypatch):
    database = tmp_path / "maximus-feedback.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO agent_plans
               (id, request, provider, model, plan_json, status, created_at, provider_slot, project_id)
               VALUES ('plan-1', 'Research a market', 'groq', 'test-model',
                       '[{"title":"Research","agent_id":"ares","objective":"Prepare summary"}]',
                       'pending', '2026-12-18T00:00:00+00:00', 1, '')"""
        )
    return database


def test_explicit_owner_feedback_is_saved_as_user_scoped_memory(tmp_path, monkeypatch):
    database = _feedback_db(tmp_path, monkeypatch)
    saved = []

    class FakeMemoryStore:
        @staticmethod
        def _reject_secrets(content):
            if "api_key" in content.casefold():
                raise ValueError("secret rejected")

        def create(self, **kwargs):
            saved.append(kwargs)
            return {"id": "memory-1"}

    monkeypatch.setattr(main, "MemoryStore", FakeMemoryStore)

    result = main.decide_agent_plan(
        "plan-1",
        AgentPlanDecision(decision="rejected", feedback="Keep future plans shorter and research-first."),
    )

    assert result.status == "rejected"
    assert len(saved) == 1
    assert saved[0]["scope"] == "user"
    assert saved[0]["actor_agent_id"] == "user"
    assert saved[0]["category"] == "feedback"
    assert saved[0]["source_type"] == "plan_feedback"
    assert saved[0]["source_ref"] == "plan-1"
    assert "Keep future plans shorter" in saved[0]["content"]
    with get_connection(database) as connection:
        assert connection.execute("SELECT status FROM agent_plans WHERE id='plan-1'").fetchone()[0] == "rejected"


def test_plan_decision_without_written_feedback_does_not_infer_preference(tmp_path, monkeypatch):
    database = _feedback_db(tmp_path, monkeypatch)
    saved = []

    class FakeMemoryStore:
        @staticmethod
        def _reject_secrets(content):
            return None

        def create(self, **kwargs):
            saved.append(kwargs)

    monkeypatch.setattr(main, "MemoryStore", FakeMemoryStore)

    result = main.decide_agent_plan("plan-1", AgentPlanDecision(decision="approved"))

    assert result.status == "approved"
    assert saved == []


def test_plan_feedback_rejects_credential_like_text_before_decision(tmp_path, monkeypatch):
    database = _feedback_db(tmp_path, monkeypatch)

    class FakeMemoryStore:
        @staticmethod
        def _reject_secrets(content):
            if "api_key" in content.casefold():
                raise ValueError("secret rejected")

    monkeypatch.setattr(main, "MemoryStore", FakeMemoryStore)

    with pytest.raises(HTTPException) as error:
        main.decide_agent_plan(
            "plan-1",
            AgentPlanDecision(decision="approved", feedback="My api_key: do-not-store"),
        )

    assert error.value.status_code == 422
    with get_connection(database) as connection:
        assert connection.execute("SELECT status FROM agent_plans WHERE id='plan-1'").fetchone()[0] == "pending"
