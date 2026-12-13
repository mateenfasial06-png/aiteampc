from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import DATABASE_PATH
from app.database import initialize_database
from app.main import app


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
