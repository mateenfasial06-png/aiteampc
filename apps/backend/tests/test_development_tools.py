from types import SimpleNamespace

from app import development_tools


def test_scanner_finds_known_editors_on_path(monkeypatch):
    def fake_which(command):
        return r"C:\\Tools\\code.exe" if command == "code" else None

    monkeypatch.setattr(development_tools.shutil, "which", fake_which)
    monkeypatch.setattr(development_tools, "os", SimpleNamespace(name="posix", environ={}))
    result = development_tools.scan_development_tools()
    assert result["count"] == 1
    assert result["tools"][0]["name"] == "Visual Studio Code"
    assert "launch_target" not in result["tools"][0]


def test_launcher_only_opens_a_discovered_tool(monkeypatch):
    target = r"C:\\Tools\\cursor.exe"
    tool_id = development_tools._tool_id("executable", target)
    monkeypatch.setattr(
        development_tools, "_discover_tools",
        lambda: [{"id": tool_id, "name": "Cursor", "source": "PATH",
                  "launch_kind": "executable", "launch_target": target}],
    )
    launched = {}
    monkeypatch.setattr(development_tools, "os", SimpleNamespace(name="nt", environ={}))
    monkeypatch.setattr(development_tools.subprocess, "Popen",
                        lambda args, **kwargs: launched.update(args=args, kwargs=kwargs))
    result = development_tools.launch_development_tool(tool_id)
    assert result["launched"] == "Cursor"
    assert launched["args"] == [target]
    assert launched["kwargs"]["shell"] is False


def test_launcher_rejects_unknown_tool_id(monkeypatch):
    monkeypatch.setattr(development_tools, "_discover_tools", lambda: [])
    monkeypatch.setattr(development_tools, "os", SimpleNamespace(name="nt", environ={}))
    try:
        development_tools.launch_development_tool("0" * 16)
    except ValueError as exc:
        assert "not found" in str(exc)
    else:
        raise AssertionError("Unknown executable IDs must not be launched")



def test_cli_coding_agent_opens_a_separate_terminal(monkeypatch):
    target = r"C:\\Tools\\opencode.cmd"
    tool_id = development_tools._tool_id("cli", target)
    monkeypatch.setattr(
        development_tools, "_discover_tools",
        lambda: [{"id": tool_id, "name": "OpenCode CLI", "source": "PATH",
                  "launch_kind": "cli", "launch_target": target}],
    )
    launched = {}
    monkeypatch.setattr(development_tools, "os", SimpleNamespace(name="nt", environ={}))
    monkeypatch.setattr(development_tools.subprocess, "Popen",
                        lambda args, **kwargs: launched.update(args=args, kwargs=kwargs))
    result = development_tools.launch_development_tool(tool_id)
    assert result["launched"] == "OpenCode CLI"
    assert launched["args"] == ["cmd.exe", "/d", "/k", f'"{target}"']
    assert launched["kwargs"]["shell"] is False


def test_launcher_opens_selected_workspace_in_discovered_editor(tmp_path, monkeypatch):
    target = r"C:\\Tools\\code.exe"
    tool_id = development_tools._tool_id("executable", target)
    project = tmp_path / "sample project"
    project.mkdir()
    monkeypatch.setattr(
        development_tools, "_discover_tools",
        lambda: [{"id": tool_id, "name": "Visual Studio Code", "source": "PATH",
                  "launch_kind": "executable", "launch_target": target}],
    )
    launched = {}
    monkeypatch.setattr(development_tools, "os", SimpleNamespace(name="nt", environ={}))
    monkeypatch.setattr(development_tools.subprocess, "Popen",
                        lambda args, **kwargs: launched.update(args=args, kwargs=kwargs))
    result = development_tools.launch_development_tool(tool_id, str(project))
    assert result["workspace_opened"] is True
    assert launched["args"] == [target, str(project.resolve())]
    assert launched["kwargs"]["cwd"] == str(project.resolve())
    assert launched["kwargs"]["shell"] is False


def test_launcher_rejects_missing_workspace_folder(tmp_path, monkeypatch):
    target = r"C:\\Tools\\code.exe"
    tool_id = development_tools._tool_id("executable", target)
    monkeypatch.setattr(
        development_tools, "_discover_tools",
        lambda: [{"id": tool_id, "name": "Visual Studio Code", "source": "PATH",
                  "launch_kind": "executable", "launch_target": target}],
    )
    monkeypatch.setattr(development_tools, "os", SimpleNamespace(name="nt", environ={}))
    try:
        development_tools.launch_development_tool(tool_id, str(tmp_path / "missing"))
    except ValueError as exc:
        assert "no longer available" in str(exc)
    else:
        raise AssertionError("A missing workspace must not be launched")


def test_scanner_finds_editor_in_common_install_root(tmp_path, monkeypatch):
    executable = tmp_path / "Programs" / "Cursor" / "Cursor.exe"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"")
    monkeypatch.setattr(development_tools.shutil, "which", lambda command: None)
    monkeypatch.setattr(development_tools, "_common_install_candidates",
                        lambda: [("Cursor", executable)])
    monkeypatch.setattr(development_tools.os, "name", "posix")
    result = development_tools.scan_development_tools()
    assert result["count"] == 1
    assert result["tools"][0]["name"] == "Cursor"
    assert result["tools"][0]["source"] == "Common install location"
