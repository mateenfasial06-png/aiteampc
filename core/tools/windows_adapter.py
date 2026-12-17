"""Windows/local adapters exposed through the shared policy-controlled registry.

These adapters wrap existing backend modules; API routes are migrated to this
registry incrementally. Never call these functions directly from model output.
"""
from __future__ import annotations
from datetime import datetime, timezone
from uuid import uuid4
from typing import Any

try:
    # Normal launcher/CI path: backend is imported as the `app` package.
    from app import browser_operator, desktop_control, development_tools, file_editor, pc_scanner, resource_manager, terminal_runner, workspace, providers, database, run_engine
except ModuleNotFoundError:
    # Fallback for tools importing the repository as a namespace package.
    from apps.backend.app import browser_operator, desktop_control, development_tools, file_editor, pc_scanner, resource_manager, terminal_runner, workspace, providers, database, run_engine

from core.tools.registry import ToolRegistry
from core.memory.store import MemoryStore
from core.tools import process_manager


def register_windows_tools(registry: ToolRegistry) -> None:
    def add(tool: str, action: str, profile: str, handler) -> None:
        registry.register(tool, action, profile, handler)

    # Emergency stop is deliberately available even while the policy is locked.
    def stop(_: dict[str, Any]) -> dict:
        desktop_control.disable()
        terminal_runner.cancel_all()
        registry.policy.set_emergency_stop(True)
        return {"stopped": True, "desktop": desktop_control.status()}

    add("system", "emergency_stop", "system_security", stop)

    # Desktop lifecycle controls. Disable is the sole owner action permitted during Emergency Stop.
    add("desktop", "enable", "pc_operator", lambda _: desktop_control.enable())
    add("desktop", "disable", "pc_operator", lambda _: desktop_control.disable())
    add("desktop", "open_secure_website", "pc_operator", lambda a: desktop_control.open_secure_website(str(a["url"])))

    # Desktop and visible-window controls.
    add("desktop", "capture_screen", "pc_operator", lambda _: desktop_control.screenshot())
    add("desktop", "inspect_visible_window", "pc_operator", lambda _: desktop_control.foreground_window())
    add("desktop", "list_windows", "pc_operator", lambda _: desktop_control.list_windows())
    add("desktop", "focus_window", "pc_operator", lambda a: desktop_control.focus_window(str(a["window_id"])))
    add("desktop", "switch_application", "pc_operator", lambda a: desktop_control.focus_window(str(a["window_id"])))
    add("desktop", "move_mouse", "pc_operator", lambda a: desktop_control.move(int(a["x"]), int(a["y"])))
    add("desktop", "click", "pc_operator", lambda a: desktop_control.click(int(a["x"]), int(a["y"]), str(a.get("button", "left")), int(a.get("clicks", 1))))
    add("desktop", "type_text", "pc_operator", lambda a: desktop_control.type_text(str(a["text"])))
    add("desktop", "press_key", "pc_operator", lambda a: desktop_control.press(str(a["key"])))
    add("desktop", "hotkey", "pc_operator", lambda a: desktop_control.hotkey(list(a["keys"])))
    add("desktop", "scroll", "pc_operator", lambda a: desktop_control.scroll(int(a["amount"])))

    # Browser actions are limited to a recognized foreground browser.
    add("browser", "list_browser_windows", "pc_operator", lambda _: browser_operator.list_windows())
    add("browser", "focus_browser", "pc_operator", lambda a: browser_operator.focus_window(str(a["window_id"])))
    add("browser", "capture_browser", "pc_operator", lambda _: browser_operator.screenshot())
    add("browser", "navigate_public_https", "pc_operator", lambda a: browser_operator.navigate(str(a["url"])))
    add("browser", "click", "pc_operator", lambda a: browser_operator.click(int(a["x"]), int(a["y"]), str(a.get("button", "left")), int(a.get("clicks", 1))))
    add("browser", "type_text", "pc_operator", lambda a: browser_operator.type_text(str(a["text"])))
    add("browser", "press_key", "pc_operator", lambda a: browser_operator.press(str(a["key"])))
    add("browser", "scroll", "pc_operator", lambda a: browser_operator.scroll(int(a["amount"])))
    add("browser", "click_visual_target", "pc_operator", lambda a: browser_operator.click_vision_target(str(a["vision_token"]), a["target_index"]))

    # Universal IDE discovery and launch.
    add("applications", "discover_installed_editors", "pc_operator", lambda _: development_tools.scan_development_tools())
    add("applications", "launch_editor", "pc_operator", lambda a: development_tools.launch_development_tool(str(a["tool_id"]), a.get("workspace_path")))

    # Workspace selection and proposal decisions are owner actions.
    add("workspace", "select_workspace", "pc_operator", lambda _: workspace.select_workspace_dialog())
    add("filesystem", "decide_file_change", "developer", lambda a: file_editor.decide_change(str(a["change_id"]), str(a["decision"])))

    # Workspace-scoped file operations. Edits and restores remain proposal-based.
    add("filesystem", "list_workspace", "pc_operator", lambda _: workspace.list_workspace_files())
    add("filesystem", "read_workspace_file", "developer", lambda a: workspace.read_workspace_text(str(a["relative_path"])))
    add("filesystem", "propose_file_edit", "developer", lambda a: file_editor.propose_edit(str(a["relative_path"]), str(a["new_content"])))
    add("filesystem", "apply_approved_edit", "developer", lambda a: file_editor.apply_change(str(a["change_id"])))
    add("filesystem", "propose_restore", "developer", lambda a: file_editor.propose_restore(str(a["change_id"])))

    # Terminal owner approval decisions are separate from command execution.
    add("terminal", "decide_command", "developer", lambda a: terminal_runner.decide_command(str(a["command_id"]), str(a["decision"])))

    # Terminal runner keeps its own exact-command approval, workspace and timeout checks.
    add("terminal", "propose_command", "developer", lambda a: terminal_runner.propose_command(str(a["command_id"])))
    add("terminal", "run_approved_command", "developer", lambda a: terminal_runner.run_command(str(a["command_id"])))
    add("terminal", "cancel_command", "developer", lambda _: (terminal_runner.cancel_all() or {"cancelled": True}))

    # Scoped memory writes always pass through the scope-aware MemoryStore.
    def create_memory_entry(args: dict[str, Any]) -> dict:
        return MemoryStore().create(
            scope=str(args["scope"]), content=str(args["content"]), actor_agent_id="user",
            owner_agent_id=str(args.get("owner_agent_id", "")), project_id=str(args.get("project_id", "")),
            category=str(args.get("category", "fact")), source_type=str(args.get("source_type", "user")),
            source_ref=str(args.get("source_ref", "")),
        )

    add("memory", "create_scoped", "memory_manager", create_memory_entry)
    add("memory", "update_scoped", "memory_manager",
        lambda a: MemoryStore().update(str(a["memory_id"]), str(a["content"]), actor_agent_id="user"))
    add("memory", "delete_scoped", "memory_manager",
        lambda a: (MemoryStore().delete(str(a["memory_id"]), actor_agent_id="user") and {"deleted": True}))

    # FALCON run controls are explicit owner actions; cancellation remains fail-safe.
    add("orchestration", "start_run", "orchestration", lambda a: run_engine.start_run(str(a["run_id"])))
    add("orchestration", "resume_run", "orchestration", lambda a: run_engine.resume_run(str(a["run_id"])))
    add("orchestration", "cancel_run", "orchestration", lambda a: run_engine.cancel_run(str(a["run_id"])))

    # Task records are owner-managed control-plane data, not specialist self-authorization.
    def create_task_record(args: dict[str, Any]) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        task = {
            "id": str(uuid4()), "title": str(args["title"]).strip(),
            "agent_id": str(args["agent_id"]), "status": "queued",
            "created_at": now, "updated_at": now,
        }
        if not task["title"]:
            raise ValueError("Task title cannot be blank.")
        with database.get_connection() as connection:
            connection.execute(
                """INSERT INTO tasks
                   (id, title, agent_id, status, created_at, updated_at)
                   VALUES (:id, :title, :agent_id, :status, :created_at, :updated_at)""",
                task,
            )
        return task

    def update_task_record(args: dict[str, Any]) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        with database.get_connection() as connection:
            cursor = connection.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
                (str(args["status"]), now, str(args["task_id"])),
            )
            if cursor.rowcount == 0:
                raise LookupError("Task not found.")
            row = connection.execute("SELECT * FROM tasks WHERE id = ?", (str(args["task_id"]),)).fetchone()
        return dict(row)

    def delete_task_record(args: dict[str, Any]) -> dict:
        with database.get_connection() as connection:
            cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (str(args["task_id"]),))
        if cursor.rowcount == 0:
            raise LookupError("Task not found.")
        return {"deleted": True}

    add("tasks", "create", "orchestration", create_task_record)
    add("tasks", "update_status", "orchestration", update_task_record)
    add("tasks", "delete", "orchestration", delete_task_record)

    # Provider secrets are written only to OS credential storage; never return or log the value.
    add("providers", "save_api_key", "system_security",
        lambda a: (providers.save_provider_key(str(a["provider"]), int(a["slot"]), str(a["api_key"]))
                   or {"saved": True, "slot": int(a["slot"])}))

    # Read-only hardware and resource inventory.
    add("system", "read_hardware_inventory", "system_security", lambda _: pc_scanner.scan_pc())
    add("system", "read_resource_usage", "system_security", lambda _: resource_manager.build_resource_status())
    add("processes", "list_ai_army_processes", "system_security", lambda _: process_manager.list_ai_army_processes())
    add("processes", "inspect_process", "system_security", lambda a: process_manager.inspect_process(int(a["pid"])))
