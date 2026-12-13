from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.config import DATABASE_PATH
from app.database import initialize_database
import app.main as main_module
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
