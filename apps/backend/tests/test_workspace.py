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


def _isolate_editor_db(tmp_path, monkeypatch):
    from app import database, file_editor
    db_path = tmp_path / "editor.sqlite3"
    monkeypatch.setattr(file_editor, "get_connection", lambda: database.get_connection(db_path))
    database.initialize_database(db_path)
    monkeypatch.setattr(file_editor, "BACKUP_DIR", tmp_path / "backups")


def test_edit_proposal_requires_exact_approval_and_creates_backup(tmp_path, monkeypatch):
    from app import file_editor
    isolate_workspace(tmp_path, monkeypatch)
    _isolate_editor_db(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    target = project / "app.py"
    target.write_text("print('old')\\n", encoding="utf-8")
    workspace.set_workspace(str(project))

    proposal = file_editor.propose_edit("app.py", "print('new')\\n")
    assert proposal["status"] == "pending"
    assert "print('old')" in proposal["diff"]
    assert target.read_text(encoding="utf-8") == "print('old')\\n"
    with pytest.raises(RuntimeError):
        file_editor.apply_change(proposal["id"])

    file_editor.decide_change(proposal["id"], "approved")
    result = file_editor.apply_change(proposal["id"])
    assert result["status"] == "applied"
    assert target.read_text(encoding="utf-8") == "print('new')\\n"
    assert (file_editor.BACKUP_DIR / result["backup_id"]).read_text(encoding="utf-8") == "print('old')\\n"


def test_edit_refuses_stale_file_after_approval(tmp_path, monkeypatch):
    from app import file_editor
    isolate_workspace(tmp_path, monkeypatch)
    _isolate_editor_db(tmp_path, monkeypatch)
    target = tmp_path / "app.py"
    target.write_text("old", encoding="utf-8")
    workspace.set_workspace(str(tmp_path))
    proposal = file_editor.propose_edit("app.py", "new")
    file_editor.decide_change(proposal["id"], "approved")
    target.write_text("changed outside AI Army", encoding="utf-8")
    with pytest.raises(RuntimeError, match="changed after preview"):
        file_editor.apply_change(proposal["id"])
    assert target.read_text(encoding="utf-8") == "changed outside AI Army"
    assert file_editor.list_changes("stale")[0]["id"] == proposal["id"]


def test_edit_rejects_secret_traversal_and_oversized_content(tmp_path, monkeypatch):
    from app import file_editor
    isolate_workspace(tmp_path, monkeypatch)
    _isolate_editor_db(tmp_path, monkeypatch)
    (tmp_path / "app.py").write_text("old", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=value", encoding="utf-8")
    workspace.set_workspace(str(tmp_path))
    with pytest.raises(ValueError):
        file_editor.propose_edit("../outside.py", "new")
    with pytest.raises(ValueError):
        file_editor.propose_edit(".env", "SECRET=changed")
    with pytest.raises(ValueError, match="200 KB"):
        file_editor.propose_edit("app.py", "x" * 200001)


def test_restore_is_a_new_proposal_not_an_automatic_overwrite(tmp_path, monkeypatch):
    from app import file_editor
    isolate_workspace(tmp_path, monkeypatch)
    _isolate_editor_db(tmp_path, monkeypatch)
    target = tmp_path / "app.py"
    target.write_text("original", encoding="utf-8")
    workspace.set_workspace(str(tmp_path))
    proposal = file_editor.propose_edit("app.py", "modified")
    file_editor.decide_change(proposal["id"], "approved")
    file_editor.apply_change(proposal["id"])
    restore = file_editor.propose_restore(proposal["id"])
    assert restore["status"] == "pending"
    assert target.read_text(encoding="utf-8") == "modified"
    file_editor.decide_change(restore["id"], "approved")
    file_editor.apply_change(restore["id"])
    assert target.read_text(encoding="utf-8") == "original"
