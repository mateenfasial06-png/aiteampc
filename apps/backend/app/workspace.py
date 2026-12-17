from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from .config import DATA_DIR
from core.tools.execution_budget import check_tool_deadline

_lock = threading.RLock()
_root: Path | None = None
_IGNORED = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".next", ".nuxt", "dist", "build", "coverage", ".idea", ".vscode"}
_TEXT_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".html", ".css", ".scss", ".json", ".md", ".txt", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".sql", ".sh", ".bat", ".cmd", ".ps1", ".java", ".cs", ".go", ".rs", ".php", ".rb", ".vue", ".svelte", ".xml", ".csv", ".gitignore", ".dockerfile"}
_SECRET_NAMES = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519", "credentials", "secrets.json", "token", "tokens.json"}
_WORKSPACE_CONFIG = DATA_DIR / "workspace.json"


def _load_saved_root() -> Path | None:
    try:
        data = json.loads(_WORKSPACE_CONFIG.read_text(encoding="utf-8"))
        raw_path = data.get("path") if isinstance(data, dict) else None
        if not isinstance(raw_path, str) or not raw_path:
            return None
        candidate = Path(raw_path).resolve(strict=True)
        return candidate if candidate.is_dir() else None
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def _save_root(candidate: Path) -> None:
    _WORKSPACE_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    temporary = _WORKSPACE_CONFIG.with_suffix(".json.tmp")
    temporary.write_text(json.dumps({"path": str(candidate)}, ensure_ascii=False), encoding="utf-8")
    temporary.replace(_WORKSPACE_CONFIG)


def select_workspace_dialog() -> dict[str, Any]:
    if os.name != "nt":
        raise RuntimeError("Workspace selection currently requires Windows.")
    from tkinter import Tk, filedialog
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askdirectory(parent=root, title="Choose an AI Army workspace")
    finally:
        root.destroy()
    if not selected:
        return {"selected": False, "workspace": None}
    return set_workspace(selected)


def set_workspace(path: str) -> dict[str, Any]:
    global _root
    candidate = Path(path).expanduser().resolve(strict=True)
    if not candidate.is_dir():
        raise ValueError("Choose an existing folder.")
    with _lock:
        _save_root(candidate)
        _root = candidate
    return {"selected": True, "workspace": {"name": candidate.name, "path": str(candidate)}}


def current_workspace() -> dict[str, Any]:
    global _root
    with _lock:
        if _root is None:
            _root = _load_saved_root()
        root = _root
    return {"selected": root is not None,
            "workspace": {"name": root.name, "path": str(root)} if root else None}


def _get_root() -> Path:
    state = current_workspace()
    if not state["selected"]:
        raise RuntimeError("Select a project folder first.")
    root = Path(state["workspace"]["path"])
    if not root.is_dir():
        raise RuntimeError("The saved workspace folder is no longer available. Select it again.")
    return root


def list_workspace_files(max_entries: int = 500, max_depth: int = 4) -> dict[str, Any]:
    check_tool_deadline()
    root = _get_root()
    entries: list[dict[str, Any]] = []
    truncated = False

    def walk(folder: Path, depth: int) -> None:
        nonlocal truncated
        check_tool_deadline()
        if depth > max_depth or len(entries) >= max_entries:
            truncated = True
            return
        try:
            children = sorted(os.scandir(folder), key=lambda item: item.name.casefold())
        except OSError:
            return
        for child in children:
            check_tool_deadline()
            if len(entries) >= max_entries:
                truncated = True
                return
            if child.name.casefold() in _IGNORED or child.name.startswith("."):
                continue
            try:
                if child.is_symlink():
                    continue
                path = Path(child.path)
                relative = path.relative_to(root).as_posix()
                if child.is_dir(follow_symlinks=False):
                    entries.append({"path": relative, "name": child.name, "kind": "folder"})
                    walk(path, depth + 1)
                elif child.is_file(follow_symlinks=False):
                    entries.append({"path": relative, "name": child.name, "kind": "file", "size": child.stat(follow_symlinks=False).st_size})
            except OSError:
                continue

    walk(root, 0)
    return {"workspace": root.name, "count": len(entries), "truncated": truncated, "entries": entries}


def _validated_target(relative_path: str) -> tuple[Path, Path]:
    check_tool_deadline()
    root = _get_root()
    if not relative_path or len(relative_path) > 500:
        raise ValueError("Provide a valid relative file path.")
    requested = Path(relative_path)
    if requested.is_absolute() or any(part in {"..", ""} for part in requested.parts):
        raise ValueError("Only paths inside the selected workspace are allowed.")
    if any(part.casefold() in _IGNORED or part.startswith(".") for part in requested.parts):
        raise ValueError("Hidden and generated folders are not accessible.")
    if requested.name.casefold() in _SECRET_NAMES or requested.name.casefold().startswith(".env"):
        raise ValueError("Secret and environment files are blocked.")
    if requested.suffix.casefold() not in _TEXT_EXTENSIONS and requested.name.casefold() not in {".gitignore", "dockerfile"}:
        raise ValueError("This file type is not in the text-file allowlist.")
    target = root.joinpath(requested)
    cursor = root
    for part in requested.parts:
        check_tool_deadline()
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError("Symbolic links are not accessible in the workspace.")
    try:
        resolved = target.resolve(strict=True)
    except OSError as exc:
        raise ValueError("Workspace file does not exist.") from exc
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError("File must remain inside the selected workspace.")
    return root, resolved


def read_workspace_text(relative_path: str) -> dict[str, Any]:
    _, resolved = _validated_target(relative_path)
    try:
        size = resolved.stat().st_size
        if size > 200_000:
            raise ValueError("File is larger than the 200 KB preview limit.")
        content = resolved.read_text(encoding="utf-8")
        check_tool_deadline()
    except UnicodeDecodeError as exc:
        raise ValueError("This file is not valid UTF-8 text.") from exc
    except OSError as exc:
        raise ValueError("Could not read this workspace file.") from exc
    return {"path": Path(relative_path).as_posix(), "size": size, "content": content}
