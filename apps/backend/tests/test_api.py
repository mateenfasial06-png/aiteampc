from __future__ import annotations

import json
import threading
import time

import pytest

from fastapi.testclient import TestClient

from app.config import DATABASE_PATH
from app.database import get_connection, initialize_database
import app.main as main_module
import app.run_engine as run_engine
from app.main import app


@pytest.fixture(autouse=True)
def reset_falcon_process_latch_between_tests():
    # Each TestClient context simulates a fresh backend process. Keep the
    # production latch sticky within a process, but isolate test cases.
    run_engine._emergency_stop_latched = False
    yield
    run_engine._emergency_stop_latched = False


def test_health_reports_fail_closed_state():
    initialize_database()
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["automation_enabled"] is False
    assert data["emergency_stop"] is True


def test_registry_contains_nine_agents():
    with TestClient(app) as client:
        response = client.get("/api/v1/agents")
    assert response.status_code == 200
    agents = response.json()
    assert len(agents) == 9
    assert {agent["id"] for agent in agents} >= {"maximus", "falcon", "titan"}


def test_task_crud_flow():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/tasks",
            json={"title": "Test local task", "agent_id": "ares"},
        )
        assert created.status_code == 201
        task = created.json()
        assert task["status"] == "queued"

        updated = client.patch(
            f"/api/v1/tasks/{task['id']}",
            json={"status": "completed"},
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "completed"

        deleted = client.delete(f"/api/v1/tasks/{task['id']}")
        assert deleted.status_code == 204


def test_unknown_agent_is_rejected():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/tasks",
            json={"title": "Should not be accepted", "agent_id": "unknown"},
        )
    assert response.status_code == 422


def test_emergency_stop_is_idempotent():
    with TestClient(app) as client:
        first = client.post("/api/v1/system/emergency-stop")
        second = client.post("/api/v1/system/emergency-stop")
    assert first.status_code == second.status_code == 200
    assert second.json()["emergency_stop"] is True
    assert second.json()["automation_enabled"] is False



def test_pc_scan_endpoint_saves_local_report(monkeypatch, tmp_path):
    sample = {
        "scanned_at": "2026-12-13T00:00:00+00:00",
        "personal_files_scanned": False,
        "network_upload": False,
    }
    monkeypatch.setattr(main_module, "scan_pc", lambda: sample)
    monkeypatch.setattr(main_module, "DATA_DIR", tmp_path)

    with TestClient(app) as client:
        response = client.post("/api/v1/system/pc-scan")

    assert response.status_code == 200
    assert response.json() == sample
    saved = json.loads((tmp_path / "pc_scan_latest.json").read_text(encoding="utf-8"))
    assert saved == sample



def test_resource_status_endpoint_returns_conservative_limits(monkeypatch):
    import app.main as main_module

    expected = {
        "policy": "conservative_estimate",
        "recommended_concurrency": {
            "heavy_local_inference": 0,
            "medium_build_or_test": 0,
            "light_background_jobs": 1,
        },
    }
    monkeypatch.setattr(main_module, "build_resource_status", lambda scan=None: expected)

    with TestClient(app) as client:
        response = client.get("/api/v1/system/resources")

    assert response.status_code == 200
    assert response.json() == expected

def test_provider_key_storage_and_chat_routes(monkeypatch):
    stored = {}
    monkeypatch.setattr(main_module, 'save_provider_key', lambda provider, slot, key: stored.update({(provider, slot): key}))
    monkeypatch.setattr(main_module, 'provider_status', lambda provider: {'provider': provider, 'configured': 1, 'slots': {'1': True, '2': False, '3': False, '4': False}})
    monkeypatch.setattr(main_module, 'test_provider', lambda provider, model, slot: {'ok': True, 'message': 'test passed'})
    monkeypatch.setattr(main_module, 'chat_completion', lambda provider, slot, model, message, agent_id, **kwargs: 'Hello from MAXIMUS')
    with TestClient(app) as client:
        saved = client.put('/api/v1/providers/groq/keys/1', json={'api_key': 'test-key-value-123'})
        status_response = client.get('/api/v1/providers/groq/status')
        tested = client.post('/api/v1/providers/groq/test', json={'model': 'llama-3.3-70b-versatile', 'slot': 1})
        chatted = client.post('/api/v1/chat', json={'provider': 'groq', 'slot': 1, 'model': 'llama-3.3-70b-versatile', 'message': 'Hello', 'agent_id': 'maximus'})
    assert saved.status_code == 200 and stored[('groq', 1)] == 'test-key-value-123'
    assert status_response.json()['configured'] == 1
    assert tested.json()['ok'] is True
    assert chatted.json()['reply'] == 'Hello from MAXIMUS'


def test_memory_requires_explicit_create_and_supports_update_delete():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/memories",
            json={"content": "Prefers Roman English replies", "category": "preference", "agent_id": "all"},
        )
        assert created.status_code == 201
        memory = created.json()
        assert memory["content"] == "Prefers Roman English replies"
        assert client.get("/api/v1/memories").json()[0]["id"] == memory["id"]

        updated = client.patch(
            f"/api/v1/memories/{memory['id']}",
            json={"content": "Prefers concise Roman English replies", "category": "preference", "agent_id": "maximus"},
        )
        assert updated.status_code == 200
        assert updated.json()["agent_id"] == "maximus"

        deleted = client.delete(f"/api/v1/memories/{memory['id']}")
        assert deleted.status_code == 204
        assert client.get("/api/v1/memories").json() == []


def test_memory_rejects_unknown_agent_and_credentials():
    with TestClient(app) as client:
        unknown = client.post("/api/v1/memories", json={"content": "hello", "agent_id": "unknown"})
        secret = client.post("/api/v1/memories", json={"content": "password: do-not-save"})
    assert unknown.status_code == 422
    assert secret.status_code == 422


def test_chat_receives_only_global_and_selected_agent_memories(monkeypatch):
    captured = {}

    def fake_chat(provider, slot, model, message, agent_id, **kwargs):
        captured.update({"message": message, "agent_id": agent_id, **kwargs})
        return "ok"

    monkeypatch.setattr(main_module, "chat_completion", fake_chat)
    with TestClient(app) as client:
        global_note = client.post("/api/v1/memories", json={"content": "Global preference note", "category": "preference", "agent_id": "all"})
        agent_note = client.post("/api/v1/memories", json={"content": "ARES research note", "category": "fact", "agent_id": "ares"})
        other_note = client.post("/api/v1/memories", json={"content": "TITAN private note", "category": "fact", "agent_id": "titan"})
        response = client.post("/api/v1/chat", json={"provider": "groq", "slot": 1, "model": "test-model", "message": "Hello", "agent_id": "ares"})
        for record in (global_note.json(), agent_note.json(), other_note.json()):
            client.delete("/api/v1/memories/" + record["id"])
    assert response.status_code == 200
    assert "Global preference note" in captured["skill_context"]
    assert "ARES research note" in captured["skill_context"]
    assert "TITAN private note" not in captured["skill_context"]
    assert captured["agent_id"] == "ares"



def test_pc_scanner_includes_software_catalogue_without_install_paths(monkeypatch):
    import app.pc_scanner as scanner

    monkeypatch.setattr(
        scanner,
        "_installed_software_inventory",
        lambda: [{"name": "Example Dev Tool", "version": "2.4", "publisher": "Example Corp"}],
    )
    report = scanner.scan_pc()
    inventory = report["software_inventory"]
    assert inventory["count"] == 1
    assert inventory["items"][0]["name"] == "Example Dev Tool"
    assert "install_path" not in inventory["items"][0]
    assert report["personal_files_scanned"] is False
    assert report["network_upload"] is False



def test_skills_catalogue_contains_nine_specialists():
    with TestClient(app) as client:
        response = client.get("/api/v1/skills")
    assert response.status_code == 200
    skills = response.json()
    assert len(skills) == 9
    by_id = {item["id"]: item for item in skills}
    assert "Source triangulation" in by_id["ares"]["skills"]
    assert "Software architecture" in by_id["axel"]["skills"]
    assert "Lead verification" in by_id["hunter"]["skills"]


def test_agent_skill_instructions_are_injected_into_chat(monkeypatch):
    captured = {}
    def fake_chat(provider, slot, model, message, agent_id, **kwargs):
        captured.update(kwargs)
        return "skill-aware response"
    monkeypatch.setattr(main_module, "chat_completion", fake_chat)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/chat",
            json={"provider": "groq", "slot": 1, "model": "test-model",
                  "message": "Research competitors", "agent_id": "ares"},
        )
    assert response.status_code == 200
    assert "Research Analyst" in captured["skill_context"]
    assert "Source triangulation" in captured["skill_context"]
    assert response.json()["reply"] == "skill-aware response"


def test_tool_catalogue_and_approval_queue_are_fail_closed():
    with TestClient(app) as client:
        catalogue = client.get("/api/v1/tools/catalogue")
        assert catalogue.status_code == 200
        entries = {item["id"]: item for item in catalogue.json()}
        assert entries["ares_web_research"]["status"] == "not_connected"
        assert entries["blaze_pc_scan"]["status"] == "available_read_only"

        invalid = client.post("/api/v1/approvals", json={
            "agent_id": "blaze", "tool_name": "arbitrary_shell_command",
            "summary": "Run an unregistered command", "details": {},
        })
        assert invalid.status_code == 422

        proposal = client.post("/api/v1/approvals", json={
            "agent_id": "axel", "tool_name": "axel_code_change",
            "summary": "Prepare a reviewed patch", "details": {"path": "src/example.py"},
        })
        assert proposal.status_code == 201
        item = proposal.json()
        assert item["status"] == "pending"

        pending = client.get("/api/v1/approvals?status_filter=pending")
        assert any(x["id"] == item["id"] for x in pending.json())

        approved = client.post(
            f"/api/v1/approvals/{item['id']}/decision",
            json={"decision": "approved"},
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "approved"

        duplicate = client.post(
            f"/api/v1/approvals/{item['id']}/decision",
            json={"decision": "rejected"},
        )
        assert duplicate.status_code == 409


def test_approval_decision_does_not_claim_tool_execution():
    with TestClient(app) as client:
        proposal = client.post("/api/v1/approvals", json={
            "agent_id": "ares", "tool_name": "ares_web_research",
            "summary": "Research a public topic", "details": {},
        }).json()
        decision = client.post(
            f"/api/v1/approvals/{proposal['id']}/decision",
            json={"decision": "approved"},
        )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"
    assert "executed" not in decision.json()


def test_falcon_plan_requires_explicit_decision_and_never_executes(monkeypatch):
    monkeypatch.setattr(
        main_module, "generate_plan",
        lambda provider, slot, model, request: [
            {"title": "Inspect project", "agent_id": "axel", "objective": "Review files and report architecture."},
            {"title": "Research risks", "agent_id": "ares", "objective": "Identify external dependencies and risks."},
        ],
    )
    with TestClient(app) as client:
        created = client.post("/api/v1/plans", json={
            "request": "Review my web project and identify improvements.",
            "provider": "groq", "slot": 1, "model": "test-model",
        })
        assert created.status_code == 201
        plan = created.json()
        assert plan["status"] == "pending"
        assert len(plan["plan"]) == 2
        assert client.get("/api/v1/plans").json()[0]["id"] == plan["id"]

        approved = client.post(
            f"/api/v1/plans/{plan['id']}/decision",
            json={"decision": "approved"},
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "approved"

        repeated = client.post(
            f"/api/v1/plans/{plan['id']}/decision",
            json={"decision": "rejected"},
        )
        assert repeated.status_code == 409
        # Approval stores a reviewed plan only; it does not create or run tasks.
        assert client.get("/api/v1/tasks").json() == []



def test_falcon_plan_rejects_secret_like_requests(monkeypatch):
    with TestClient(app) as client:
        secret = client.post("/api/v1/plans", json={
            "request": "Use this password: do-not-send",
            "provider": "groq", "slot": 1, "model": "test-model",
        })
    assert secret.status_code == 422


def test_chat_persists_and_reuses_bounded_conversation_history(monkeypatch):
    calls = []

    def fake_chat(provider, slot, model, message, agent_id, **kwargs):
        calls.append({"message": message, "history": kwargs.get("history", [])})
        return f"Assistant reply {len(calls)}"

    monkeypatch.setattr(main_module, "chat_completion", fake_chat)
    with TestClient(app) as client:
        first = client.post("/api/v1/chat", json={
            "provider": "groq", "slot": 1, "model": "test-model",
            "message": "My project is called Atlas.", "agent_id": "maximus",
        })
        conversation_id = first.json()["conversation_id"]
        second = client.post("/api/v1/chat", json={
            "provider": "groq", "slot": 1, "model": "test-model",
            "message": "What is my project called?", "agent_id": "maximus",
            "conversation_id": conversation_id,
        })
        changed_model = client.post("/api/v1/chat", json={
            "provider": "groq", "slot": 1, "model": "different-model",
            "message": "Continue.", "agent_id": "maximus",
            "conversation_id": conversation_id,
        })
    assert first.status_code == second.status_code == 200
    assert second.json()["conversation_id"] == conversation_id
    assert calls[0]["history"] == []
    assert calls[1]["history"] == [
        {"role": "user", "content": "My project is called Atlas."},
        {"role": "assistant", "content": "Assistant reply 1"},
    ]
    assert changed_model.status_code == 409


def test_chat_rejects_malformed_conversation_id():
    with TestClient(app) as client:
        response = client.post("/api/v1/chat", json={
            "provider": "groq", "slot": 1, "model": "test-model",
            "message": "Continue.", "agent_id": "maximus",
            "conversation_id": "not-a-uuid",
        })
    assert response.status_code == 422


def test_falcon_queue_requires_approval_and_creates_dependency_order(monkeypatch):
    monkeypatch.setattr(main_module, "generate_plan", lambda *args: [
        {"title": "Inspect", "agent_id": "axel", "objective": "Review local code."},
        {"title": "Research", "agent_id": "ares", "objective": "Compare public documentation."},
        {"title": "Summarize", "agent_id": "maximus", "objective": "Prepare findings."},
    ])
    with TestClient(app) as client:
        plan = client.post("/api/v1/plans", json={
            "request": "Review a project safely.", "provider": "groq", "slot": 1, "model": "test-model"
        }).json()
        blocked = client.post(f"/api/v1/plans/{plan['id']}/enqueue")
        assert blocked.status_code == 409
        client.post(f"/api/v1/plans/{plan['id']}/decision", json={"decision": "approved"})
        queued = client.post(f"/api/v1/plans/{plan['id']}/enqueue")
        assert queued.status_code == 200
        run = queued.json()
        assert run["status"] == "queued"
        assert [step["status"] for step in run["steps"]] == ["queued", "blocked", "blocked"]
        assert run["steps"][0]["depends_on_step_id"] is None
        assert run["steps"][1]["depends_on_step_id"] == run["steps"][0]["id"]
        assert run["steps"][2]["depends_on_step_id"] == run["steps"][1]["id"]
        duplicate = client.post(f"/api/v1/plans/{plan['id']}/enqueue")
        assert duplicate.status_code == 409
        assert client.get("/api/v1/runs").json()[0]["id"] == run["id"]
        assert client.get("/api/v1/tasks").json() == []


def test_falcon_queued_run_can_be_cancelled_before_execution(monkeypatch):
    monkeypatch.setattr(main_module, "generate_plan", lambda *args: [
        {"title": "Review", "agent_id": "axel", "objective": "Read source only."}
    ])
    with TestClient(app) as client:
        plan = client.post("/api/v1/plans", json={
            "request": "Review a project.", "provider": "groq", "slot": 1, "model": "test-model"
        }).json()
        client.post(f"/api/v1/plans/{plan['id']}/decision", json={"decision": "approved"})
        run = client.post(f"/api/v1/plans/{plan['id']}/enqueue").json()
        cancelled = client.post(f"/api/v1/runs/{run['id']}/cancel")
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"
        assert cancelled.json()["steps"][0]["status"] == "cancelled"
        repeated = client.post(f"/api/v1/runs/{run['id']}/cancel")
        assert repeated.status_code == 409


def test_falcon_run_executes_specialists_in_dependency_order(monkeypatch):
    calls = []
    finished = threading.Event()
    release_worker = threading.Event()

    monkeypatch.setattr(main_module, "generate_plan", lambda *args: [
        {"title": "Inspect", "agent_id": "axel", "objective": "Review the supplied project brief."},
        {"title": "Research", "agent_id": "ares", "objective": "Compare the findings from the prior step."},
    ])

    def fake_agent(provider, slot, model, message, agent_id, **kwargs):
        calls.append({"provider": provider, "slot": slot, "agent": agent_id, "message": message})
        if len(calls) == 2:
            finished.set()
        release_worker.wait(3)
        return f"{agent_id.upper()} verified analytical result."

    monkeypatch.setattr(run_engine, "chat_completion", fake_agent)
    with TestClient(app) as client:
        plan_response = client.post("/api/v1/plans", json={
            "request": "Analyze a software project.", "provider": "groq", "slot": 2, "model": "test-model"
        })
        assert plan_response.status_code == 201
        plan = plan_response.json()
        approved = client.post(f"/api/v1/plans/{plan['id']}/decision", json={"decision": "approved"})
        assert approved.status_code == 200
        queued = client.post(f"/api/v1/plans/{plan['id']}/enqueue")
        run_id = queued.json()["id"]
        started = client.post(f"/api/v1/runs/{run_id}/start")
        assert started.status_code == 200
        assert started.json()["status"] == "running"
        assert client.post(f"/api/v1/runs/{run_id}/start").status_code == 409
        release_worker.set()
        assert finished.wait(3), "Agent worker did not reach the second model step."
        deadline = time.monotonic() + 3
        result = client.get("/api/v1/runs").json()[0]
        while result["status"] == "running" and time.monotonic() < deadline:
            time.sleep(0.01)
            result = client.get("/api/v1/runs").json()[0]

    assert result["status"] == "completed"
    assert [step["status"] for step in result["steps"]] == ["completed", "completed"]
    assert [call["agent"] for call in calls] == ["axel", "ares"]
    assert all(call["slot"] == 2 for call in calls)
    assert "AXEL verified analytical result." in calls[1]["message"]


def test_falcon_emergency_stop_cancels_active_model_worker(monkeypatch):
    entered = threading.Event()
    release = threading.Event()

    monkeypatch.setattr(main_module, "generate_plan", lambda *args: [
        {"title": "Analyze", "agent_id": "ares", "objective": "Analyze public information only."}
    ])

    def blocked_agent(*args, **kwargs):
        entered.set()
        release.wait(3)
        return "Late result must not be committed."

    monkeypatch.setattr(run_engine, "chat_completion", blocked_agent)
    with TestClient(app) as client:
        plan = client.post("/api/v1/plans", json={
            "request": "Analyze a public topic.", "provider": "groq", "slot": 1, "model": "test-model"
        }).json()
        client.post(f"/api/v1/plans/{plan['id']}/decision", json={"decision": "approved"})
        run = client.post(f"/api/v1/plans/{plan['id']}/enqueue").json()
        started = client.post(f"/api/v1/runs/{run['id']}/start")
        assert started.status_code == 200
        assert entered.wait(2)
        stopped = client.post("/api/v1/system/emergency-stop")
        assert stopped.status_code == 200
        assert client.get("/api/v1/runs").json()[0]["status"] == "cancelled"
        release.set()
        time.sleep(0.05)
        final = client.get("/api/v1/runs").json()[0]
        blocked_start = client.post(f"/api/v1/runs/{run['id']}/start")
        second_plan = client.post("/api/v1/plans", json={
            "request": "Review another public topic.", "provider": "groq", "slot": 1, "model": "test-model"
        }).json()
        client.post(f"/api/v1/plans/{second_plan['id']}/decision", json={"decision": "approved"})
        blocked_enqueue = client.post(f"/api/v1/plans/{second_plan['id']}/enqueue")

    assert blocked_start.status_code == 409
    assert "Emergency Stop is active" in blocked_start.json()["detail"]
    assert blocked_enqueue.status_code == 409
    assert "Emergency Stop is active" in blocked_enqueue.json()["detail"]
    assert final["status"] == "cancelled"
    assert final["steps"][0]["status"] == "cancelled"
    assert final["steps"][0]["result"] == ""


def test_falcon_worker_retries_provider_once_and_saves_attempt_count(monkeypatch):
    calls = []
    second_attempt = threading.Event()
    release = threading.Event()

    monkeypatch.setattr(main_module, "generate_plan", lambda *args: [
        {"title": "Analyze", "agent_id": "ares", "objective": "Summarize the supplied public topic."}
    ])

    def flaky_agent(*args, **kwargs):
        calls.append(len(calls) + 1)
        if len(calls) == 1:
            raise TimeoutError("temporary provider issue")
        second_attempt.set()
        release.wait(3)
        return "Recovered result after one retry."

    monkeypatch.setattr(run_engine, "chat_completion", flaky_agent)
    with TestClient(app) as client:
        plan = client.post("/api/v1/plans", json={
            "request": "Summarize a public topic.", "provider": "groq", "slot": 1, "model": "test-model"
        }).json()
        client.post(f"/api/v1/plans/{plan['id']}/decision", json={"decision": "approved"})
        run = client.post(f"/api/v1/plans/{plan['id']}/enqueue").json()
        started = client.post(f"/api/v1/runs/{run['id']}/start")
        assert started.status_code == 200
        assert second_attempt.wait(3), "Worker did not retry the provider call."
        release.set()
        deadline = time.monotonic() + 3
        result = client.get("/api/v1/runs").json()[0]
        while result["status"] == "running" and time.monotonic() < deadline:
            time.sleep(0.01)
            result = client.get("/api/v1/runs").json()[0]

    assert result["status"] == "completed"
    assert result["steps"][0]["attempts"] == 2
    assert result["steps"][0]["result"] == "Recovered result after one retry."
    assert len(calls) == 2



def test_falcon_failed_step_cancels_dependants_and_never_calls_them(monkeypatch):
    calls = []
    monkeypatch.setattr(main_module, "generate_plan", lambda *args: [
        {"title": "Inspect", "agent_id": "axel", "objective": "Inspect the supplied project."},
        {"title": "Summarize", "agent_id": "maximus", "objective": "Summarize the inspection."},
    ])

    def failing_agent(provider, slot, model, message, agent_id, **kwargs):
        calls.append(agent_id)
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(run_engine, "chat_completion", failing_agent)
    with TestClient(app) as client:
        plan = client.post("/api/v1/plans", json={
            "request": "Inspect a project safely.", "provider": "groq", "slot": 1, "model": "test-model"
        }).json()
        client.post(f"/api/v1/plans/{plan['id']}/decision", json={"decision": "approved"})
        run = client.post(f"/api/v1/plans/{plan['id']}/enqueue").json()
        started = client.post(f"/api/v1/runs/{run['id']}/start")
        assert started.status_code == 200

        deadline = time.monotonic() + 3
        result = client.get("/api/v1/runs").json()[0]
        while result["status"] == "running" and time.monotonic() < deadline:
            time.sleep(0.01)
            result = client.get("/api/v1/runs").json()[0]

    assert result["status"] == "failed"
    assert [step["status"] for step in result["steps"]] == ["failed", "cancelled"]
    assert result["steps"][0]["attempts"] == 2
    assert calls == ["axel", "axel"]


def test_falcon_restart_recovery_fails_running_run_and_cancels_remaining_steps(monkeypatch):
    monkeypatch.setattr(main_module, "generate_plan", lambda *args: [
        {"title": "Inspect", "agent_id": "axel", "objective": "Inspect the supplied project."},
        {"title": "Summarize", "agent_id": "maximus", "objective": "Summarize the inspection."},
    ])
    with TestClient(app) as client:
        plan = client.post("/api/v1/plans", json={
            "request": "Inspect a project safely.", "provider": "groq", "slot": 1, "model": "test-model"
        }).json()
        client.post(f"/api/v1/plans/{plan['id']}/decision", json={"decision": "approved"})
        run = client.post(f"/api/v1/plans/{plan['id']}/enqueue").json()

        with get_connection() as connection:
            connection.execute(
                "UPDATE task_runs SET status='running', started_at=?, updated_at=? WHERE id=?",
                ("2026-12-16T00:00:00+00:00", "2026-12-16T00:00:00+00:00", run["id"]),
            )
            connection.execute(
                "UPDATE run_steps SET status='running' WHERE run_id=? AND step_index=0",
                (run["id"],),
            )

        assert run_engine.recover_interrupted_runs() >= 1
        recovered = client.get("/api/v1/runs").json()[0]

    assert recovered["id"] == run["id"]
    assert recovered["status"] == "failed"
    assert [step["status"] for step in recovered["steps"]] == ["failed", "cancelled"]
    assert "Backend restarted" in recovered["steps"][0]["error"]


def test_browser_workflow_api_persists_bounded_queue():
    with TestClient(app) as client:
        initial = client.get("/api/v1/browser/workflow")
        assert initial.status_code == 200
        assert isinstance(initial.json()["steps"], list)

        saved = client.put("/api/v1/browser/workflow", json={"steps": [
            {"id": "step-one", "label": "Open menu", "purpose": "Select the visible menu"},
            {"id": "step-two", "label": "Choose settings", "purpose": "Select the settings item"},
        ]})
        assert saved.status_code == 200
        assert len(saved.json()["steps"]) == 2

        reloaded = client.get("/api/v1/browser/workflow")
    assert reloaded.status_code == 200
    assert [step["id"] for step in reloaded.json()["steps"]] == ["step-one", "step-two"]


def test_browser_workflow_api_rejects_duplicate_ids_and_more_than_five_steps():
    with TestClient(app) as client:
        duplicate = client.put("/api/v1/browser/workflow", json={"steps": [
            {"id": "same", "label": "First", "purpose": "First target"},
            {"id": "same", "label": "Second", "purpose": "Second target"},
        ]})
        too_many = client.put("/api/v1/browser/workflow", json={"steps": [
            {"id": f"step-{i}", "label": f"Target {i}", "purpose": "Visible target"} for i in range(6)
        ]})
    assert duplicate.status_code == 422
    assert too_many.status_code == 422


def test_browser_workflow_event_history_is_append_only_and_ordered():
    with TestClient(app) as client:
        first = client.post("/api/v1/browser/workflow/events", json={
            "step_id": "step-a", "label": "Open menu", "event_type": "queued", "detail": "Added to queue"
        })
        second = client.post("/api/v1/browser/workflow/events", json={
            "step_id": "step-a", "label": "Open menu", "event_type": "clicked", "detail": "Approved visible click"
        })
        history = client.get("/api/v1/browser/workflow/events?limit=10")
    assert first.status_code == 200
    assert second.status_code == 200
    assert history.status_code == 200
    events = history.json()["events"]
    assert [event["event_type"] for event in events[:2]] == ["clicked", "queued"]
    assert events[0]["step_id"] == "step-a"
    assert events[0]["detail"] == "Approved visible click"


def test_browser_workflow_event_history_rejects_invalid_values():
    with TestClient(app) as client:
        invalid_type = client.post("/api/v1/browser/workflow/events", json={
            "step_id": "step-a", "label": "Open menu", "event_type": "password-read"
        })
        oversized_detail = client.post("/api/v1/browser/workflow/events", json={
            "step_id": "step-a", "label": "Open menu", "event_type": "blocked", "detail": "x" * 501
        })
        invalid_limit = client.get("/api/v1/browser/workflow/events?limit=101")
    assert invalid_type.status_code == 422
    assert oversized_detail.status_code == 422
    assert invalid_limit.status_code == 422
