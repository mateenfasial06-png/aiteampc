from datetime import datetime, timezone
import json

import pytest
from fastapi import HTTPException

from apps.backend.app import main
from apps.backend.app.database import get_connection, initialize_database


def test_agent_message_history_returns_structured_handoffs_in_order(tmp_path, monkeypatch):
    database = tmp_path / "agent-messages.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO agent_plans(id,request,provider,model,plan_json,status,created_at,decided_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("plan-msg", "Prepare a research brief", "groq", "model", "[]", "approved", now, now),
        )
        connection.execute(
            """INSERT INTO task_runs(id,plan_id,status,created_at,updated_at,started_at,finished_at)
               VALUES(?,?,?,?,?,?,?)""",
            ("run-msg", "plan-msg", "completed", now, now, now, now),
        )
        connection.execute(
            """INSERT INTO run_steps
               (id,run_id,step_index,title,agent_id,objective,status,depends_on_step_id,attempts,result,error,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            ("step-msg", "run-msg", 0, "Research", "ares", "Find sources", "completed", None, 1, "{}", "", now, now),
        )
        first_payload = {"findings": ["Source checked"], "assumptions": [], "uncertainties": [], "evidence_limits": [], "completion_note": "Research ready"}
        connection.execute(
            """INSERT INTO agent_messages
               (id,run_id,step_id,sender_agent_id,recipient_agent_id,message_type,payload_json,created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("msg-1", "run-msg", "step-msg", "ares", "falcon", "handoff", json.dumps(first_payload), now),
        )
        connection.execute(
            """INSERT INTO agent_messages
               (id,run_id,step_id,sender_agent_id,recipient_agent_id,message_type,payload_json,created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("msg-2", "run-msg", "step-msg", "falcon", "maximus", "delegation", json.dumps({"from_agent": "ares", "evidence": first_payload}), now),
        )

    result = main.list_agent_messages("run-msg")
    assert result["total"] == 2
    assert [message["message_type"] for message in result["messages"]] == ["handoff", "delegation"]
    assert result["messages"][0]["payload"]["completion_note"] == "Research ready"
    assert result["messages"][1]["recipient_agent_id"] == "maximus"


def test_agent_message_history_rejects_unknown_run_and_invalid_limit(tmp_path, monkeypatch):
    database = tmp_path / "agent-messages-validation.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(database))
    with pytest.raises(HTTPException) as missing:
        main.list_agent_messages("missing-run")
    assert missing.value.status_code == 404
    with pytest.raises(HTTPException):
        main.list_agent_messages("missing-run", limit=201)
