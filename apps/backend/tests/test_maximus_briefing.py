import json
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def _seed_completed_run(database):
    initialize_database(database)
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO agent_plans(id,request,provider,model,plan_json,status,created_at,decided_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("plan-brief", "Prepare a concise project report", "groq", "llama", "[]", "approved", now, now),
        )
        connection.execute(
            """INSERT INTO task_runs(id,plan_id,status,created_at,updated_at,started_at,finished_at,review_json)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("run-brief", "plan-brief", "completed", now, now, now, now,
             json.dumps({"verdict": "needs_attention", "summary": "Most work is covered.", "gaps": ["One item needs checking."]})),
        )
        connection.execute(
            """INSERT INTO run_steps
               (id,run_id,step_index,title,agent_id,objective,status,depends_on_step_id,attempts,result,error,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            ("step-brief", "run-brief", 0, "Research", "ares", "Research", "completed", None, 1, "{}", "", now, now),
        )
        handoff = {
            "verdict": "needs_attention", "summary": "Most work is covered.",
            "gaps": ["One item needs checking."], "run_id": "run-brief",
            "instruction": "Present an owner briefing.",
        }
        connection.execute(
            """INSERT INTO agent_messages
               (id,run_id,step_id,sender_agent_id,recipient_agent_id,message_type,payload_json,created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("msg-brief", "run-brief", "step-brief", "falcon", "maximus", "delegation", json.dumps(handoff), now),
        )


def test_maximus_briefing_uses_final_review_and_saved_profile(tmp_path, monkeypatch):
    database = tmp_path / "maximus-briefing.sqlite3"
    _seed_completed_run(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus"], "primary_provider": "groq",
        "language": "roman_urdu", "response_style": "concise_stepwise",
    })
    captured = {}
    def fake_chat(provider, slot, model, message, agent_id, skill_context=None, history=None):
        captured.update(provider=provider, slot=slot, model=model, agent_id=agent_id,
                        message=message, system=skill_context)
        return "Final briefing"
    monkeypatch.setattr(main, "chat_completion", fake_chat)
    monkeypatch.setattr(main, "record_audit_event", lambda *args, **kwargs: "audit")
    result = main.create_maximus_briefing("run-brief", main.MaximusBriefingPayload(model="llama-3.3-70b-versatile", slot=2))
    assert result["briefing"]["content"] == "Final briefing"
    assert captured["provider"] == "groq" and captured["slot"] == 2
    assert captured["agent_id"] == "maximus"
    assert "Roman Urdu" in captured["system"]
    assert "needs_attention" in captured["message"]
    assert "One item needs checking." in captured["message"]
    assert result["created"] is True


def test_maximus_briefing_is_idempotent_and_does_not_call_provider_twice(tmp_path, monkeypatch):
    database = tmp_path / "maximus-briefing-idempotent.sqlite3"
    _seed_completed_run(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus"], "primary_provider": "groq",
        "language": "english", "response_style": "balanced",
    })
    monkeypatch.setattr(main, "chat_completion", lambda *args, **kwargs: "First briefing")
    monkeypatch.setattr(main, "record_audit_event", lambda *args, **kwargs: "audit")
    payload = main.MaximusBriefingPayload(model="llama-3.3-70b-versatile")
    first = main.create_maximus_briefing("run-brief", payload)
    def fail_if_called(*args, **kwargs):
        raise AssertionError("Provider should not be called for an existing briefing.")
    monkeypatch.setattr(main, "chat_completion", fail_if_called)
    second = main.create_maximus_briefing("run-brief", payload)
    assert first["briefing"]["content"] == second["briefing"]["content"] == "First briefing"
    assert second["created"] is False


def test_maximus_briefing_rejects_incomplete_run(tmp_path, monkeypatch):
    database = tmp_path / "maximus-briefing-incomplete.sqlite3"
    _seed_completed_run(database)
    with get_connection(database) as connection:
        connection.execute("UPDATE task_runs SET status='running' WHERE id='run-brief'")
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(main, "get_profile", lambda: {
        "enabled_agents": ["maximus"], "primary_provider": "groq",
        "language": "english", "response_style": "balanced",
    })
    with pytest.raises(HTTPException) as error:
        main.create_maximus_briefing("run-brief", main.MaximusBriefingPayload(model="llama-3.3-70b-versatile"))
    assert error.value.status_code == 409
