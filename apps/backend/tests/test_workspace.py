import pytest

from app import workspace


def isolate_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "_root", None)
    monkeypatch.setattr(workspace, "_WORKSPACE_CONFIG", tmp_path / "data" / "workspace.json")


def test_workspace_lists_visible_files_and_skips_generated_folders(tmp_path, monkeypatch):
    isolate_workspace(tmp_path, monkeypatch)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("print('hello')", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "ignored.js").write_text("ignored", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=hidden", encoding="utf-8")
    workspace.set_workspace(str(tmp_path))
    result = workspace.list_workspace_files()
    paths = [entry["path"] for entry in result["entries"]]
    assert "src/app.py" in paths
    assert not any("node_modules" in path for path in paths)
    assert ".env" not in paths


def test_workspace_reads_utf8_text_inside_selected_folder(tmp_path, monkeypatch):
    isolate_workspace(tmp_path, monkeypatch)
    (tmp_path / "README.md").write_text("# Demo\nHello", encoding="utf-8")
    workspace.set_workspace(str(tmp_path))
    assert workspace.read_workspace_text("README.md")["content"] == "# Demo\nHello"


@pytest.mark.parametrize("relative_path", ["../outside.txt", ".env", "folder/.env.local", "image.png"])
def test_workspace_blocks_traversal_secrets_and_binary_files(tmp_path, monkeypatch, relative_path):
    isolate_workspace(tmp_path, monkeypatch)
    (tmp_path / "folder").mkdir()
    (tmp_path / "outside.txt").write_text("no", encoding="utf-8")
    workspace.set_workspace(str(tmp_path))
    with pytest.raises(ValueError):
        workspace.read_workspace_text(relative_path)


def test_workspace_requires_user_selected_folder(monkeypatch, tmp_path):
    isolate_workspace(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError):
        workspace.list_workspace_files()


def test_workspace_selection_persists_across_backend_restart(tmp_path, monkeypatch):
    isolate_workspace(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    workspace.set_workspace(str(project))
    monkeypatch.setattr(workspace, "_root", None)
    restored = workspace.current_workspace()
    assert restored["selected"] is True
    assert restored["workspace"]["path"] == str(project.resolve())


def test_workspace_does_not_restore_missing_folder(tmp_path, monkeypatch):
    isolate_workspace(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    workspace.set_workspace(str(project))
    project.rmdir()
    monkeypatch.setattr(workspace, "_root", None)
    assert workspace.current_workspace()["selected"] is False
