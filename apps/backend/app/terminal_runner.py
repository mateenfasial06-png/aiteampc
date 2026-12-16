from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

from .database import get_connection
from .workspace import _get_root

MAX_TIMEOUT_SECONDS = 120
MAX_OUTPUT_BYTES = 24_000
_lock = threading.RLock()
_active: dict[str, subprocess.Popen] = {}
_cancelled = threading.Event()

COMMANDS = {
    "python_version": ("python", "Show the active Python version"),
    "pytest": ("pytest", "Run the project's pytest suite"),
    "git_status": ("git", "Show the project's Git working-tree status"),
    "git_diff": ("git", "Show the project's unstaged Git diff"),
    "node_version": ("node", "Show the installed Node.js version"),
    "npm_version": ("npm", "Show the installed npm version"),
    "npm_test": ("npm", "Run the project's existing npm test script"),
    "npm_build": ("npm", "Run the project's existing npm build script"),
    "dotnet_test": ("dotnet", "Run the project's .NET tests"),
    "dotnet_build": ("dotnet", "Build the project's .NET solution or project"),
}


def _external_argv(executable: str, *arguments: str) -> list[str]:
    # Windows PATH commonly resolves npm to npm.cmd, which CreateProcess cannot
    # launch directly. Only fixed, internally selected arguments reach cmd.exe.
    if os.name == "nt" and Path(executable).suffix.casefold() in {".cmd", ".bat"}:
        command_line = '"' + executable + '" ' + " ".join(arguments)
        return [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c", command_line]
    return [executable, *arguments]


def _command_argv(command_id: str, root: Path) -> list[str]:
    if command_id not in COMMANDS:
        raise ValueError("Command is not in the approved terminal allowlist.")
    if command_id == "python_version":
        return [sys.executable, "--version"]
    if command_id == "pytest":
        return [sys.executable, "-m", "pytest", "-q"]
    if command_id in {"git_status", "git_diff"}:
        executable = shutil.which("git")
        if not executable:
            raise RuntimeError("Git was not found on PATH.")
        return [executable, "status", "--short", "--branch"] if command_id == "git_status" else [executable, "diff", "--"]
    if command_id == "node_version":
        executable = shutil.which("node")
        if not executable:
            raise RuntimeError("Node.js was not found on PATH.")
        return [executable, "--version"]
    if command_id in {"npm_version", "npm_test", "npm_build"}:
        executable = shutil.which("npm")
        if not executable:
            raise RuntimeError("npm was not found on PATH.")
        if command_id == "npm_version":
            return _external_argv(executable, "--version")
        package = root / "package.json"
        if not package.is_file():
            raise ValueError("No package.json exists in the selected workspace root.")
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("The workspace package.json is not valid JSON.") from exc
        script = "test" if command_id == "npm_test" else "build"
        if not isinstance(data.get("scripts"), dict) or not data["scripts"].get(script):
            raise ValueError(f"No existing npm '{script}' script is defined.")
        return _external_argv(executable, "run", script)
    if command_id in {"dotnet_test", "dotnet_build"}:
        executable = shutil.which("dotnet")
        if not executable:
            raise RuntimeError(".NET SDK was not found on PATH.")
        projects = list(root.glob("*.sln")) + list(root.glob("*.slnx")) + list(root.glob("*.csproj"))
        if not projects:
            raise ValueError("No .NET solution or project was found in the workspace root.")
        verb = "test" if command_id == "dotnet_test" else "build"
        return [executable, verb, str(sorted(projects)[0]), "--nologo"]
    raise ValueError("Unsupported terminal command.")


def propose_command(command_id: str) -> dict:
    root = _get_root()
    argv = _command_argv(command_id, root)
    command_id_value = str(uuid4())
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO terminal_commands
               (id, command_key, argv_json, workspace_path, status, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (command_id_value, command_id, json.dumps(argv), str(root), _now()),
        )
        row = connection.execute("SELECT * FROM terminal_commands WHERE id=?", (command_id_value,)).fetchone()
    return _public(row)


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _public(row) -> dict:
    return {
        "id": row["id"], "command_key": row["command_key"],
        "command": row["argv_json"], "workspace": row["workspace_path"],
        "status": row["status"], "created_at": row["created_at"],
        "decided_at": row["decided_at"], "finished_at": row["finished_at"],
        "exit_code": row["exit_code"],
    }


def list_commands() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute("SELECT * FROM terminal_commands ORDER BY created_at DESC LIMIT 50").fetchall()
    return [_public(row) for row in rows]


def decide_command(command_id: str, decision: str) -> dict:
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected.")
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM terminal_commands WHERE id=?", (command_id,)).fetchone()
        if row is None:
            raise LookupError("Terminal command proposal not found.")
        if row["status"] != "pending":
            raise RuntimeError("This command proposal has already been decided.")
        connection.execute(
            "UPDATE terminal_commands SET status=?, decided_at=? WHERE id=? AND status='pending'",
            (decision, _now(), command_id),
        )
        updated = connection.execute("SELECT * FROM terminal_commands WHERE id=?", (command_id,)).fetchone()
    return _public(updated)


def _terminate_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=5, check=False, shell=False,
            )
        else:
            process.terminate()
    except (OSError, subprocess.TimeoutExpired):
        try:
            process.kill()
        except OSError:
            pass


def cancel_all() -> None:
    _cancelled.set()
    with _lock:
        processes = list(_active.values())
    for process in processes:
        _terminate_process(process)


def reset_cancel_lock() -> None:
    """Re-enable the bounded runner only after every child process has exited."""
    with _lock:
        active = [process for process in _active.values() if process.poll() is None]
        if active:
            raise RuntimeError("Cannot reset terminal cancellation while child processes are active.")
        _cancelled.clear()


def run_command(command_id: str) -> dict:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM terminal_commands WHERE id=?", (command_id,)).fetchone()
    if row is None:
        raise LookupError("Terminal command proposal not found.")
    if row["status"] != "approved":
        raise RuntimeError("This exact terminal command must be approved before it can run.")
    root = _get_root()
    saved_root = Path(row["workspace_path"]).resolve(strict=True)
    if saved_root != root.resolve(strict=True):
        raise RuntimeError("Selected workspace changed after command approval. Create a fresh proposal.")
    argv = json.loads(row["argv_json"])
    expected = _command_argv(row["command_key"], root)
    if argv != expected:
        raise RuntimeError("The approved command no longer matches the allowlist. Create a fresh proposal.")

    if _cancelled.is_set():
        raise RuntimeError("Terminal runner is locked by Emergency Stop. Restart AI Army before running more commands.")
    output_parts: list[bytes] = []
    output_size = 0
    output_lock = threading.Lock()
    overflow = threading.Event()
    timed_out = False
    cancelled = False

    process = subprocess.Popen(
        argv, cwd=str(root), shell=False, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0,
    )
    with _lock:
        _active[command_id] = process

    def collect_output():
        nonlocal output_size
        assert process.stdout is not None
        while True:
            chunk = process.stdout.read(4096)
            if not chunk:
                break
            with output_lock:
                remaining = MAX_OUTPUT_BYTES - output_size
                if remaining > 0:
                    output_parts.append(chunk[:remaining])
                    output_size += min(len(chunk), remaining)
                if len(chunk) > remaining:
                    overflow.set()
                    break

    reader = threading.Thread(target=collect_output, daemon=True)
    reader.start()
    started = time.monotonic()
    try:
        while process.poll() is None:
            if _cancelled.is_set():
                cancelled = True
                _terminate_process(process)
                break
            if overflow.is_set():
                _terminate_process(process)
                break
            if time.monotonic() - started > MAX_TIMEOUT_SECONDS:
                timed_out = True
                _terminate_process(process)
                break
            time.sleep(0.1)
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        _terminate_process(process)
        process.wait(timeout=5)
    finally:
        reader.join(timeout=2)
        if process.stdout:
            process.stdout.close()
        with _lock:
            _active.pop(command_id, None)

    output = b"".join(output_parts).decode("utf-8", errors="replace")
    if cancelled:
        final_status = "cancelled"
    elif timed_out:
        final_status = "timed_out"
    elif overflow.is_set():
        final_status = "output_limited"
    else:
        final_status = "completed" if process.returncode == 0 else "failed"
    finished = _now()
    with get_connection() as connection:
        connection.execute(
            """UPDATE terminal_commands SET status=?, finished_at=?, exit_code=?
               WHERE id=? AND status='approved'""",
            (final_status, finished, process.returncode, command_id),
        )
    return {
        "id": command_id, "status": final_status,
        "exit_code": process.returncode, "output": output,
        "output_truncated": overflow.is_set(),
        "timeout_seconds": MAX_TIMEOUT_SECONDS,
    }
