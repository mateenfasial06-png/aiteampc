from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

_lock = threading.RLock()
_root: Path | None = None
_IGNORED = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__",
            ".next", ".nuxt", "dist", "build", "coverage", ".idea", ".vscode"}
_TEXT_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".html",
                    ".css", ".scss", ".json", ".md", ".txt", ".yaml", ".yml",
                    ".toml", ".ini", ".cfg", ".sql", ".sh", ".bat", ".cmd", ".ps1",
                    ".java", ".cs", ".go", ".rs", ".php", ".rb", ".vue", ".svelte",
                    ".xml", ".csv", ".gitignore", ".dockerfile"}
_SECRET_NAMES = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519",
                 "credentials", "secrets.json", "token", "tokens.json"}


def select_workspace_dialog() -> dict[str, Any]:
    """Open a native folder picker; the user chooses the only workspace root."""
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
        _root = candidate
    return {"selected": True, "workspace": {"name": candidate.name, "path": str(candidate)}}


def current_workspace() -> dict[str, Any]:
    with _lock:
        root = _root
    return {"selected": root is not None,
            "workspace": {"name": root.name, "path": str(root)} if root else None}


def _get_root() -> Path:
    with _lock:
        root = _root
    if root is None or not root.is_dir():
        raise RuntimeError("Select a project folder first.")
    return root


def list_workspace_files(max_entries: int = 500, max_depth: int = 4) -> dict[str, Any]:
    root = _get_root()
    entries: list[dict[str, Any]] = []
    truncated = False

    def walk(folder: Path, depth: int) -> None:
        nonlocal truncated
        if depth > max_depth or len(entries) >= max_entries:
            truncated = True
            return
        try:
            children = sorted(os.scandir(folder), key=lambda item: item.name.casefold())
        except OSError:
            return
        for child in children:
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
                    entries.append({"path": relative, "name": child.name, "kind": "file",
                                    "size": child.stat(follow_symlinks=False).st_size})
            except OSError:
                continue

    walk(root, 0)
    return {"workspace": root.name, "count": len(entries), "truncated": truncated, "entries": entries}


def read_workspace_text(relative_path: str) -> dict[str, Any]:
    root = _get_root()
    if not relative_path or len(relative_path) > 500:
        raise ValueError("Provide a valid relative file path.")
    requested = Path(relative_path)
    if requested.is_absolute() or any(part in {"..", ""} for part in requested.parts):
        raise ValueError("Only paths inside the selected workspace are allowed.")
    if any(part.casefold() in _IGNORED or part.startswith(".") for part in requested.parts):
        raise ValueError("Hidden and generated folders are not readable in this preview.")
    if requested.name.casefold() in _SECRET_NAMES or requested.name.casefold().startswith(".env"):
        raise ValueError("Secret and environment files are blocked.")
    if requested.suffix.casefold() not in _TEXT_EXTENSIONS and requested.name.casefold() not in {".gitignore", "dockerfile"}:
        raise ValueError("This file type is not in the text-preview allowlist.")
    target = root.joinpath(requested)
    try:
        resolved = target.resolve(strict=True)
        if not resolved.is_relative_to(root) or not resolved.is_file():
            raise ValueError("File must remain inside the selected workspace.")
        cursor = root
        for part in requested.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError("Symbolic links are not opened in workspace preview.")
        size = resolved.stat().st_size
        if size > 200_000:
            raise ValueError("File is larger than the 200 KB preview limit.")
        content = resolved.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("This file is not valid UTF-8 text.") from exc
    except OSError as exc:
        raise ValueError("Could not read this workspace file.") from exc
    return {"path": requested.as_posix(), "size": size, "content": content}
