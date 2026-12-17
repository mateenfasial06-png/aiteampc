from __future__ import annotations

import difflib
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .config import DATA_DIR
from .database import get_connection
from .workspace import _validated_target
from core.tools.execution_budget import check_tool_deadline

MAX_EDIT_BYTES = 200_000
BACKUP_DIR = DATA_DIR / "workspace_backups"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _public(row) -> dict:
    return {
        "id": row["id"], "path": row["relative_path"],
        "old_hash": row["old_hash"], "new_hash": row["new_hash"],
        "diff": row["diff"], "status": row["status"],
        "created_at": row["created_at"], "decided_at": row["decided_at"],
        "backup_id": row["backup_id"],
    }


def propose_edit(relative_path: str, new_content: str) -> dict:
    check_tool_deadline()
    if len(new_content.encode("utf-8")) > MAX_EDIT_BYTES:
        raise ValueError("Edited file exceeds the 200 KB limit.")
    _, target = _validated_target(relative_path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("Only existing regular files can be edited.")
    try:
        old_content = target.read_text(encoding="utf-8")
        check_tool_deadline()
    except UnicodeDecodeError as exc:
        raise ValueError("Only UTF-8 text files can be edited.") from exc
    if old_content == new_content:
        raise ValueError("The proposed content is identical; no change is needed.")
    old_hash, new_hash = _hash(old_content), _hash(new_content)
    diff = "".join(difflib.unified_diff(
        old_content.splitlines(keepends=True),
        new_content.splitlines(keepends=True),
        fromfile=f"a/{relative_path}", tofile=f"b/{relative_path}",
    ))
    change_id, created = str(uuid4()), _now()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO workspace_changes
               (id, relative_path, old_content, new_content, old_hash, new_hash, diff, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
            (change_id, Path(relative_path).as_posix(), old_content, new_content,
             old_hash, new_hash, diff, created),
        )
        row = connection.execute("SELECT * FROM workspace_changes WHERE id=?", (change_id,)).fetchone()
    return _public(row)


def list_changes(status_filter: str | None = None) -> list[dict]:
    query, params = "SELECT * FROM workspace_changes", ()
    if status_filter:
        if status_filter not in {"pending", "approved", "rejected", "applied", "stale"}:
            raise ValueError("Invalid change status.")
        query += " WHERE status=?"
        params = (status_filter,)
    query += " ORDER BY created_at DESC LIMIT 100"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [_public(row) for row in rows]


def decide_change(change_id: str, decision: str) -> dict:
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected.")
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM workspace_changes WHERE id=?", (change_id,)).fetchone()
        if row is None:
            raise LookupError("Change proposal not found.")
        if row["status"] != "pending":
            raise RuntimeError("This proposal has already been decided.")
        connection.execute(
            "UPDATE workspace_changes SET status=?, decided_at=? WHERE id=? AND status='pending'",
            (decision, _now(), change_id),
        )
        updated = connection.execute("SELECT * FROM workspace_changes WHERE id=?", (change_id,)).fetchone()
    return _public(updated)


def apply_change(change_id: str) -> dict:
    check_tool_deadline()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM workspace_changes WHERE id=?", (change_id,)).fetchone()
    if row is None:
        raise LookupError("Change proposal not found.")
    if row["status"] != "approved":
        raise RuntimeError("This exact change must be approved before it can be applied.")
    _, target = _validated_target(row["relative_path"])
    current = target.read_text(encoding="utf-8")
    check_tool_deadline()
    if _hash(current) != row["old_hash"]:
        with get_connection() as connection:
            connection.execute("UPDATE workspace_changes SET status='stale' WHERE id=? AND status='approved'", (change_id,))
        raise RuntimeError("File changed after preview. Create a fresh proposal.")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup_id = f"{change_id}.bak"
    backup_path = BACKUP_DIR / backup_id
    with backup_path.open("x", encoding="utf-8", newline="") as stream:
        stream.write(current)
        stream.flush()
        os.fsync(stream.fileno())
    temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="") as stream:
            stream.write(row["new_content"])
            stream.flush()
            os.fsync(stream.fileno())
        check_tool_deadline()
        if target.is_symlink() or _hash(target.read_text(encoding="utf-8")) != row["old_hash"]:
            raise RuntimeError("File changed during apply. No replacement was made.")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    with get_connection() as connection:
        connection.execute(
            "UPDATE workspace_changes SET status='applied', backup_id=? WHERE id=? AND status='approved'",
            (backup_id, change_id),
        )
    return {"id": change_id, "path": row["relative_path"], "status": "applied", "backup_id": backup_id}


def propose_restore(change_id: str) -> dict:
    check_tool_deadline()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM workspace_changes WHERE id=?", (change_id,)).fetchone()
    if row is None or row["status"] != "applied" or not row["backup_id"]:
        raise RuntimeError("Only an applied change with a backup can be restored.")
    backup = BACKUP_DIR / row["backup_id"]
    if not backup.is_file() or backup.is_symlink():
        raise RuntimeError("The backup is unavailable.")
    restored_content = backup.read_text(encoding="utf-8")
    check_tool_deadline()
    return propose_edit(row["relative_path"], restored_content)
