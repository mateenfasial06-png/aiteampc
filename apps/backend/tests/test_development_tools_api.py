from fastapi.testclient import TestClient

from app import development_tools
from app.main import app


def test_development_tools_api_lists_available_editors(monkeypatch):
    monkeypatch.setattr(development_tools, "scan_development_tools", lambda: {
        "platform_supported": True,
        "count": 1,
        "tools": [{"id": "a" * 16, "name": "VS Code", "source": "PATH"}],
        "complete": False,
    })
    with TestClient(app) as client:
        response = client.get("/api/v1/development-tools")
    assert response.status_code == 200
    assert response.json()["tools"][0]["name"] == "VS Code"


def test_development_tools_api_launch_requires_scanned_id(monkeypatch):
    monkeypatch.setattr(development_tools, "launch_development_tool",
                        lambda tool_id, workspace_path=None: {"launched": "Cursor", "source": "PATH", "workspace_opened": False})
    with TestClient(app) as client:
        response = client.post("/api/v1/development-tools/launch",
                               json={"tool_id": "a" * 16})
    assert response.status_code == 200
    assert response.json()["launched"] == "Cursor"
