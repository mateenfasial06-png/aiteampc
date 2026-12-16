from __future__ import annotations

import threading

import pytest

from app import workspace, terminal_runner
from app.database import get_connection, initialize_database


def setup_runner(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.setattr(workspace, "_root", None)
    monkeypatch.setattr(workspace, "_WORKSPACE_CONFIG", tmp_path / "data" / "workspace.json")
    workspace.set_workspace(str(root))
    database = tmp_path / "ai-army.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(terminal_runner, "get_connection", lambda: get_connection(database))
    monkeypatch.setattr(terminal_runner, "_cancelled", threading.Event())
    return root


def test_terminal_command_requires_approval_and_runs_allowlisted_python(tmp_path, monkeypatch):
    setup_runner(tmp_path, monkeypatch)
    proposal = terminal_runner.propose_command("python_version")
    assert proposal["status"] == "pending"
    with pytest.raises(RuntimeError, match="must be approved"):
        terminal_runner.run_command(proposal["id"])
    terminal_runner.decide_command(proposal["id"], "approved")
    result = terminal_runner.run_command(proposal["id"])
    assert result["status"] == "completed"
    assert result["exit_code"] == 0
    assert "Python" in result["output"]


def test_terminal_runner_rejects_unknown_commands(tmp_path, monkeypatch):
    setup_runner(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="allowlist"):
        terminal_runner.propose_command("powershell")


def test_terminal_runner_rejects_repeated_decisions(tmp_path, monkeypatch):
    setup_runner(tmp_path, monkeypatch)
    proposal = terminal_runner.propose_command("python_version")
    terminal_runner.decide_command(proposal["id"], "rejected")
    with pytest.raises(RuntimeError, match="already been decided"):
        terminal_runner.decide_command(proposal["id"], "approved")


def test_emergency_stop_locks_terminal_runner_until_restart(tmp_path, monkeypatch):
    setup_runner(tmp_path, monkeypatch)
    proposal = terminal_runner.propose_command("python_version")
    terminal_runner.decide_command(proposal["id"], "approved")
    terminal_runner.cancel_all()
    with pytest.raises(RuntimeError, match="locked by Emergency Stop"):
        terminal_runner.run_command(proposal["id"])
