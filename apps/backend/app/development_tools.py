from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from core.tools.execution_budget import check_tool_deadline

# Deliberately limited to common development editors and IDEs. No arbitrary executable paths.
COMMANDS = {
    "code": "Visual Studio Code",
    "code-insiders": "Visual Studio Code Insiders",
    "cursor": "Cursor",
    "windsurf": "Windsurf",
    "devenv": "Microsoft Visual Studio",
    "pycharm64": "PyCharm",
    "idea64": "IntelliJ IDEA",
    "webstorm64": "WebStorm",
    "rider64": "JetBrains Rider",
    "studio64": "Android Studio",
    "sublime_text": "Sublime Text",
    "notepad++": "Notepad++",
    "zed": "Zed",
}
CLI_COMMANDS = {
    "opencode": "OpenCode CLI",
    "aider": "Aider CLI",
    "claude": "Claude Code CLI",
}

NAME_HINTS = (
    "visual studio code", "vs code", "code - insiders", "cursor", "windsurf",
    "visual studio", "pycharm", "intellij", "webstorm", "rider",
    "android studio", "sublime text", "notepad++", "zed", "opencode", "aider", "claude code",
)


def _tool_id(kind: str, path: str) -> str:
    return hashlib.sha256((kind + "|" + path.casefold()).encode("utf-8")).hexdigest()[:16]


def _is_development_name(value: str) -> bool:
    normalized = value.casefold()
    return any(hint in normalized for hint in NAME_HINTS)


def _common_install_candidates() -> list[tuple[str, Path]]:
    """Check a small set of predictable Windows install roots; never crawl whole disks."""
    env = os.environ
    local = Path(env["LOCALAPPDATA"]) if env.get("LOCALAPPDATA") else None
    program = Path(env["ProgramFiles"]) if env.get("ProgramFiles") else None
    program_x86 = Path(env["ProgramFiles(x86)"]) if env.get("ProgramFiles(x86)") else None
    candidates: list[tuple[str, Path]] = []
    roots = [root for root in (program, program_x86) if root]
    if local:
        user_programs = local / "Programs"
        candidates.extend([
            ("Visual Studio Code", user_programs / "Microsoft VS Code" / "Code.exe"),
            ("Visual Studio Code Insiders", user_programs / "Microsoft VS Code Insiders" / "Code - Insiders.exe"),
            ("Cursor", user_programs / "Cursor" / "Cursor.exe"),
            ("Windsurf", user_programs / "Windsurf" / "Windsurf.exe"),
            ("Sublime Text", user_programs / "Sublime Text" / "sublime_text.exe"),
            ("Notepad++", user_programs / "Notepad++" / "notepad++.exe"),
            ("Zed", user_programs / "Zed" / "Zed.exe"),
        ])
    for root in roots:
        candidates.extend([
            ("Visual Studio Code", root / "Microsoft VS Code" / "Code.exe"),
            ("Visual Studio Code Insiders", root / "Microsoft VS Code Insiders" / "Code - Insiders.exe"),
            ("Cursor", root / "Cursor" / "Cursor.exe"),
            ("Windsurf", root / "Windsurf" / "Windsurf.exe"),
            ("Sublime Text", root / "Sublime Text" / "sublime_text.exe"),
            ("Notepad++", root / "Notepad++" / "notepad++.exe"),
            ("Android Studio", root / "Android Studio" / "bin" / "studio64.exe"),
            ("Zed", root / "Zed" / "Zed.exe"),
        ])
    for root in (program, program_x86):
        if not root:
            continue
        vs_root = root / "Microsoft Visual Studio"
        try:
            for executable in vs_root.glob("*/*/Common7/IDE/devenv.exe"):
                candidates.append(("Microsoft Visual Studio", executable))
        except OSError:
            pass
        jetbrains = root / "JetBrains"
        try:
            for product in jetbrains.glob("*/bin"):
                for exe, name in (
                    ("pycharm64.exe", "PyCharm"), ("idea64.exe", "IntelliJ IDEA"),
                    ("webstorm64.exe", "WebStorm"), ("rider64.exe", "JetBrains Rider"),
                    ("studio64.exe", "Android Studio"),
                ):
                    candidates.append((name, product / exe))
        except OSError:
            pass
    return candidates


def _discover_tools() -> list[dict[str, str]]:
    """Find known coding editors from PATH and Start Menu shortcuts; read-only."""
    check_tool_deadline()
    found: dict[str, dict[str, str]] = {}

    for command, display_name in COMMANDS.items():
        check_tool_deadline()
        executable = shutil.which(command)
        if executable:
            key = _tool_id("executable", executable)
            found[key] = {
                "id": key, "name": display_name, "source": "PATH",
                "launch_kind": "executable", "launch_target": executable,
            }

    for command, display_name in CLI_COMMANDS.items():
        check_tool_deadline()
        executable = shutil.which(command)
        if executable:
            key = _tool_id("cli", executable)
            found[key] = {
                "id": key, "name": display_name, "source": "PATH",
                "launch_kind": "cli", "launch_target": executable,
            }

    for display_name, candidate in _common_install_candidates():
        check_tool_deadline()
        try:
            if not candidate.is_file():
                continue
            resolved = str(candidate.resolve(strict=True))
            key = _tool_id("executable", resolved)
            found[key] = {
                "id": key, "name": display_name, "source": "Common install location",
                "launch_kind": "executable", "launch_target": resolved,
            }
        except (OSError, RuntimeError):
            continue

    if os.name == "nt":
        roots = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
        ]
        for root in roots:
            if not root.is_dir():
                continue
            try:
                shortcuts = root.rglob("*.lnk")
                for shortcut in shortcuts:
                    check_tool_deadline()
                    try:
                        if not _is_development_name(shortcut.stem):
                            continue
                        resolved = str(shortcut.resolve(strict=True))
                        key = _tool_id("shortcut", resolved)
                        found[key] = {
                            "id": key, "name": shortcut.stem[:120], "source": "Start Menu shortcut",
                            "launch_kind": "shortcut", "launch_target": resolved,
                        }
                    except (OSError, RuntimeError):
                        continue
            except OSError:
                continue

    tools = sorted(found.values(), key=lambda item: item["name"].casefold())
    return tools


def scan_development_tools() -> dict[str, Any]:
    tools = _discover_tools()
    public_tools = [{key: value for key, value in item.items() if key != "launch_target"} for item in tools]
    return {
        "platform_supported": os.name == "nt",
        "count": len(public_tools),
        "tools": public_tools,
        "scope": "Known development editors found on PATH, common Windows install roots and Windows Start Menu shortcuts.",
        "complete": False,
        "note": "Portable editors, uncommon custom install locations, and unregistered tools may still be missed.",
    }


def launch_development_tool(tool_id: str, workspace_path: str | None = None) -> dict[str, str | bool]:
    """Launch only a freshly discovered IDE; workspace paths are validated directories."""
    check_tool_deadline()
    if os.name != "nt":
        raise RuntimeError("Development-app launching is currently supported on Windows only.")
    tools = _discover_tools()
    selected = next((item for item in tools if item["id"] == tool_id), None)
    if selected is None:
        raise ValueError("That editor was not found in the latest development-tools scan.")
    target = selected["launch_target"]
    folder = None
    if workspace_path:
        try:
            folder = Path(workspace_path).expanduser().resolve(strict=True)
        except OSError as exc:
            raise ValueError("The selected workspace folder is no longer available.") from exc
        if not folder.is_dir():
            raise ValueError("The selected workspace is not an existing folder.")
    opens_folder = bool(folder) and selected["name"] != "Notepad++"
    folder_arg = str(folder) if opens_folder and folder else None
    if selected["launch_kind"] == "shortcut":
        if folder_arg:
            os.startfile(target, "open", f'"{folder_arg}"', str(folder))  # type: ignore[attr-defined]
        else:
            os.startfile(target)  # type: ignore[attr-defined]
    elif selected["launch_kind"] == "cli":
        subprocess.Popen(["cmd.exe", "/d", "/k", f'"{target}"'], cwd=str(folder) if folder else None,
                          shell=False, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    elif Path(target).suffix.casefold() in {".cmd", ".bat"}:
        if folder_arg:
            os.startfile(target, "open", f'"{folder_arg}"', str(folder))  # type: ignore[attr-defined]
        else:
            os.startfile(target)  # type: ignore[attr-defined]
    else:
        args = [target, folder_arg] if folder_arg else [target]
        subprocess.Popen(args, cwd=str(folder) if folder else None, shell=False, close_fds=True)
    return {"launched": selected["name"], "source": selected["source"],
            "workspace_opened": opens_folder}
