from fastapi.testclient import TestClient

from app import workspace
from app.main import app


def test_workspace_status_reports_unselected(monkeypatch):
    monkeypatch.setattr(workspace, "_root", None)
    with TestClient(app) as client:
        response = client.get("/api/v1/workspace")
    assert response.status_code == 200
    assert response.json()["selected"] is False


def test_workspace_read_api_returns_only_selected_folder_file(tmp_path, monkeypatch):
    (tmp_path / "main.py").write_text("print('ok')", encoding="utf-8")
    monkeypatch.setattr(workspace, "_root", None)
    workspace.set_workspace(str(tmp_path))
    with TestClient(app) as client:
        response = client.post("/api/v1/workspace/read", json={"path": "main.py"})
        blocked = client.post("/api/v1/workspace/read", json={"path": "../secret.txt"})
    assert response.status_code == 200
    assert response.json()["content"] == "print('ok')"
    assert blocked.status_code == 422
