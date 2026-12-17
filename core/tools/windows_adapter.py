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
    from app import browser_operator, desktop_control, development_tools, file_editor, pc_scanner, resource_manager, terminal_runner, workspace, providers, database, run_engine, orchestration, voice
except ModuleNotFoundError:
    # Fallback for tools importing the repository as a namespace package.
    from apps.backend.app import browser_operator, desktop_control, development_tools, file_editor, pc_scanner, resource_manager, terminal_runner, workspace, providers, database, run_engine, orchestration, voice

from core.tools.registry import ToolRegistry
from core.memory.store import MemoryStore
from core.knowledge.store import KnowledgeStore
from core.projects.store import ProjectStore
from core.trading.paper import PaperTradingStore
from core.tools import process_manager
from core.skills.registry import resolve_agent_skills, set_skill_package_enabled, rollback_skill_package_version


def register_windows_tools(registry: ToolRegistry, agent_authorizer=None) -> None:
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

    def analyze_visible_browser(args: dict[str, Any]) -> dict:
        # Capture and analyze within the registered owner action so the route cannot
        # supply a stale/client-provided screenshot or register arbitrary vision tokens.
        capture = browser_operator.screenshot()
        analysis = providers.analyze_image(
            "gemini", int(args["slot"]), str(args["model"]), str(args["prompt"]), capture["image_base64"]
        )
        vision_token = browser_operator.register_vision_targets(capture, analysis)
        return {
            "analysis": analysis, "provider": "gemini", "model": str(args["model"]),
            "vision_token": vision_token, "image_base64": capture["image_base64"],
            "width": capture["width"], "height": capture["height"],
            "browser_title": capture["browser_title"],
            "note": "Suggestions only. No browser actions were performed.",
        }

    add("browser", "analyze_visible_page", "pc_operator", analyze_visible_browser)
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
        if str(args["scope"]) == "project":
            ProjectStore().get(str(args.get("project_id", "")))
        return MemoryStore().create(
            scope=str(args["scope"]), content=str(args["content"]), actor_agent_id="user",
            owner_agent_id=str(args.get("owner_agent_id", "")), project_id=str(args.get("project_id", "")),
            category=str(args.get("category", "fact")), source_type=str(args.get("source_type", "user")),
            source_ref=str(args.get("source_ref", "")), confidence=args.get("confidence", 1.0),
            sensitivity=str(args.get("sensitivity", "normal")), expires_at=args.get("expires_at"),
        )

    add("memory", "create_scoped", "memory_manager", create_memory_entry)
    add("memory", "update_scoped", "memory_manager",
        lambda a: MemoryStore().update(
            str(a["memory_id"]), str(a["content"]), actor_agent_id="user",
            category=a.get("category"), confidence=a.get("confidence"),
            sensitivity=a.get("sensitivity"), expires_at=a.get("expires_at"),
            expected_version=a.get("expected_version"),
        ))
    add("memory", "delete_scoped", "memory_manager",
        lambda a: (MemoryStore().delete(str(a["memory_id"]), actor_agent_id="user") and {"deleted": True}))
    add("memory", "archive_scoped", "memory_manager",
        lambda a: MemoryStore().archive(str(a["memory_id"]), actor_agent_id="user"))
    add("memory", "restore_scoped", "memory_manager",
        lambda a: MemoryStore().restore(str(a["memory_id"]), actor_agent_id="user"))

    # TITAN paper ledger: local simulation only; no exchange or brokerage connections.
    add("paper_trading", "create_portfolio", "finance_analysis_only", lambda a: PaperTradingStore().create_portfolio(
        name=str(a["name"]), base_currency=str(a["base_currency"]), initial_cash=a["initial_cash"],
    ))
    add("paper_trading", "set_mark_price", "finance_analysis_only", lambda a: PaperTradingStore().set_mark_price(
        portfolio_id=str(a["portfolio_id"]), symbol=str(a["symbol"]),
        mark_price=a["mark_price"], trade_currency=str(a["trade_currency"]),
    ))
    add("paper_trading", "record_trade", "finance_analysis_only", lambda a: {
        **PaperTradingStore().record_trade(
            portfolio_id=str(a["portfolio_id"]), symbol=str(a["symbol"]), side=str(a["side"]),
            quantity=a["quantity"], price=a["price"], fee=a.get("fee", 0),
            trade_currency=str(a["trade_currency"]), notes=str(a.get("notes", "")),
        ),
        "simulation_only": True,
    })

    # Skill package activation is an owner-controlled local configuration action.
    add("skills", "set_enabled", "system_security", lambda a: set_skill_package_enabled(
        str(a["skill_id"]), a["enabled"], actor="local_user",
    ))
    add("skills", "rollback_version", "system_security", lambda a: rollback_skill_package_version(
        str(a["skill_id"]), str(a["version"]), actor="local_user",
    ))

    # Project ownership and agent assignments remain local owner decisions.
    add("projects", "create", "system_security", lambda a: ProjectStore().create(
        name=str(a["name"]), description=str(a.get("description", "")), agent_ids=a.get("agent_ids", []),
    ))
    add("projects", "assign_agents", "system_security", lambda a: ProjectStore().assign_agents(
        str(a["project_id"]), a.get("agent_ids", []),
    ))

    # Local conversation retention controls; deletion is explicit and owner-only.
    def delete_conversation(args: dict[str, Any]) -> dict:
        conversation_id = str(args["conversation_id"])
        with database.get_connection() as connection:
            cursor = connection.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))
        if cursor.rowcount != 1:
            raise LookupError("Conversation not found.")
        database.record_audit_event("conversation_deleted", actor="local_user", target=conversation_id,
                                    outcome="success")
        return {"deleted": True, "conversation_id": conversation_id}

    add("conversations", "delete", "personal_assistant", delete_conversation)

    # Owner-managed knowledge library. Agents receive read-only knowledge context.
    add("knowledge", "create", "system_security", lambda a: KnowledgeStore().create(
        title=str(a["title"]), content=str(a["content"]), source_uri=str(a.get("source_uri", "")),
        source_type=str(a.get("source_type", "user")), tags=a.get("tags", []),
    ))
    add("knowledge", "update", "system_security", lambda a: KnowledgeStore().update(
        str(a["record_id"]), title=str(a["title"]), content=str(a["content"]),
        source_uri=str(a.get("source_uri", "")), source_type=str(a.get("source_type", "user")),
        tags=a.get("tags", []), expected_version=a.get("expected_version"),
    ))
    add("knowledge", "archive", "system_security", lambda a: KnowledgeStore().archive(str(a["record_id"])))
    add("knowledge", "delete", "system_security", lambda a: (KnowledgeStore().delete(str(a["record_id"])) or {"deleted": True}))

    # FALCON plan lifecycle. Draft generation never approves or executes a plan.
    def create_agent_plan(args: dict[str, Any]) -> dict:
        request_text = str(args["request"]).strip()
        project_id = str(args.get("project_id") or "")
        project = ProjectStore().get(project_id) if project_id else None
        if project and not project["workspace_available"]:
            raise RuntimeError("The selected project workspace is no longer active; select it again before planning.")
        assigned_agents = set(project["agent_ids"]) if project else None
        steps = orchestration.generate_plan(str(args["provider"]), int(args["slot"]), str(args["model"]), request_text)
        if not callable(agent_authorizer):
            raise PermissionError("Canonical agent authorization is unavailable.")
        for step in steps:
            agent_authorizer(step["agent_id"])
            if assigned_agents is not None and step["agent_id"] not in assigned_agents:
                raise PermissionError("FALCON assigned a specialist that is not assigned to the selected project.")
        now = datetime.now(timezone.utc).isoformat()
        plan_id = str(uuid4())
        with database.get_connection() as connection:
            connection.execute(
                """INSERT INTO agent_plans
                   (id, request, provider, model, plan_json, status, created_at, provider_slot, project_id)
                   VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?)""",
                (plan_id, request_text, str(args["provider"]), str(args["model"]),
                 __import__("json").dumps(steps, ensure_ascii=False), now, int(args["slot"]), project_id),
            )
        database.record_audit_event("agent_plan_created", actor="falcon", target=plan_id,
                                    outcome="success", metadata={"step_count": len(steps), "provider": str(args["provider"])})
        return {"id": plan_id, "request": request_text, "provider": str(args["provider"]),
                "model": str(args["model"]), "project_id": project_id, "plan": steps,
                "status": "pending", "created_at": now, "decided_at": None}

    def decide_agent_plan(args: dict[str, Any]) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        with database.get_connection() as connection:
            cursor = connection.execute(
                "UPDATE agent_plans SET status=?, decided_at=? WHERE id=? AND status='pending'",
                (str(args["decision"]), now, str(args["plan_id"])),
            )
            if cursor.rowcount == 0:
                exists = connection.execute("SELECT 1 FROM agent_plans WHERE id=?", (str(args["plan_id"]),)).fetchone()
                if not exists:
                    raise LookupError("Plan not found.")
                raise RuntimeError("This plan has already been decided.")
            row = connection.execute("SELECT * FROM agent_plans WHERE id=?", (str(args["plan_id"]),)).fetchone()
        database.record_audit_event("agent_plan_decided", actor="local_user", target=str(args["plan_id"]),
                                    outcome="success", metadata={"decision": str(args["decision"])})
        result = dict(row)
        result["plan"] = __import__("json").loads(result.pop("plan_json"))
        return result

    def enqueue_agent_plan(args: dict[str, Any]) -> dict:
        run_engine.ensure_accepting_runs()
        if not callable(agent_authorizer):
            raise PermissionError("Canonical agent authorization is unavailable.")
        now = datetime.now(timezone.utc).isoformat()
        run_id = str(uuid4())
        plan_id = str(args["plan_id"])
        with database.get_connection() as connection:
            plan = connection.execute("SELECT * FROM agent_plans WHERE id=?", (plan_id,)).fetchone()
            if not plan:
                raise LookupError("Plan not found.")
            if plan["status"] != "approved":
                raise RuntimeError("Only an approved plan can be queued.")
            project_id = str(plan["project_id"] or "")
            project = ProjectStore().get(project_id) if project_id else None
            if project and not project["workspace_available"]:
                raise RuntimeError("The selected project workspace changed after planning.")
            assigned_agents = set(project["agent_ids"]) if project else None
            queued_count = connection.execute(
                "SELECT COUNT(*) AS total FROM task_runs WHERE status='queued'"
            ).fetchone()
            if queued_count and queued_count["total"] >= 10:
                raise RuntimeError("FALCON queue is full; complete or cancel queued runs first.")
            if connection.execute("SELECT 1 FROM task_runs WHERE plan_id=?", (plan_id,)).fetchone():
                raise RuntimeError("This plan already has a task run.")
            steps = __import__("json").loads(plan["plan_json"])
            if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
                raise ValueError("Saved plan is invalid.")
            for step in steps:
                if not isinstance(step, dict) or not isinstance(step.get("agent_id"), str):
                    raise PermissionError("Saved plan contains an invalid agent assignment.")
                agent_authorizer(step["agent_id"])
                if assigned_agents is not None and step["agent_id"] not in assigned_agents:
                    raise PermissionError("Saved plan contains an agent not assigned to its project.")
                if not isinstance(step.get("title"), str) or not step["title"].strip() or not isinstance(step.get("objective"), str) or not step["objective"].strip():
                    raise ValueError("Saved plan contains an invalid step.")
                selected_skills = resolve_agent_skills(step["agent_id"], step.get("skill_ids", []))
                step["skill_ids"] = [item["id"] for item in selected_skills]
            connection.execute(
                "INSERT INTO task_runs(id, plan_id, status, created_at, updated_at) VALUES (?, ?, 'queued', ?, ?)",
                (run_id, plan_id, now, now),
            )
            previous_id = None
            for index, step in enumerate(steps):
                step_id = str(uuid4())
                connection.execute(
                    """INSERT INTO run_steps
                       (id, run_id, step_index, title, agent_id, objective, status, depends_on_step_id,
                        skill_ids_json, project_id, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (step_id, run_id, index, step["title"].strip(), step["agent_id"], step["objective"].strip(),
                     "queued" if index == 0 else "blocked", previous_id,
                     __import__("json").dumps(step["skill_ids"], ensure_ascii=False), project_id, now, now),
                )
                previous_id = step_id
        database.record_audit_event("agent_plan_enqueued", actor="local_user", target=run_id,
                                    outcome="success", metadata={"plan_id": plan_id, "step_count": len(steps)})
        return {"run_id": run_id}

    add("orchestration", "create_plan", "orchestration", create_agent_plan)
    add("orchestration", "decide_plan", "orchestration", decide_agent_plan)
    add("orchestration", "enqueue_plan", "orchestration", enqueue_agent_plan)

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
    def save_provider_credential(args: dict[str, Any]) -> dict:
        provider_name, slot_number = str(args["provider"]), int(args["slot"])
        providers.save_provider_key(provider_name, slot_number, str(args["api_key"]))
        database.record_audit_event("provider_key_saved", actor="local_user", target=provider_name,
                                    outcome="success", metadata={"slot": slot_number})
        return {"saved": True, "provider": provider_name, "slot": slot_number}

    add("providers", "save_api_key", "system_security", save_provider_credential)

    # Browser workflow persistence is an owner-only local configuration action.
    def save_browser_workflow(args: dict[str, Any]) -> dict:
        steps = args["steps"]
        encoded = __import__("json").dumps(steps, ensure_ascii=False, separators=(",", ":"))
        now = datetime.now(timezone.utc).isoformat()
        with database.get_connection() as connection:
            connection.execute(
                """INSERT INTO browser_workflows(id, steps_json, updated_at)
                   VALUES ('default', ?, ?)
                   ON CONFLICT(id) DO UPDATE SET steps_json=excluded.steps_json, updated_at=excluded.updated_at""",
                (encoded, now),
            )
        database.record_audit_event("browser_workflow_saved", actor="local_user", target="default",
                                    outcome="success", metadata={"step_count": len(steps)})
        return {"steps": steps, "updated_at": now}

    def record_browser_workflow_event(args: dict[str, Any]) -> dict:
        event_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        event = {"id": event_id, "step_id": str(args["step_id"]), "label": str(args["label"]),
                 "event_type": str(args["event_type"]), "detail": str(args.get("detail", "")),
                 "created_at": now}
        with database.get_connection() as connection:
            connection.execute(
                """INSERT INTO browser_workflow_events
                   (id, step_id, label, event_type, detail, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (event_id, event["step_id"], event["label"], event["event_type"], event["detail"], now),
            )
        return event

    add("browser_workflow", "save", "pc_operator", save_browser_workflow)
    add("browser_workflow", "record_event", "pc_operator", record_browser_workflow_event)

    def run_pc_inventory_scan(_: dict[str, Any]) -> dict:
        report = pc_scanner.scan_pc()
        data_dir = database.DATABASE_PATH.parent
        data_dir.mkdir(parents=True, exist_ok=True)
        target = data_dir / "pc_scan_latest.json"
        temporary = data_dir / "pc_scan_latest.json.tmp"
        temporary.write_text(__import__("json").dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        temporary.replace(target)
        return report

    add("system", "run_pc_scan", "system_security", run_pc_inventory_scan)

    # Durable scheduler. Due jobs only enter an explicit-confirmation state.
    from core.scheduler.engine import validate_schedule_input, is_due, next_occurrence

    def create_scheduled_job(args: dict[str, Any]) -> dict:
        local_time, zone_name, task_text = validate_schedule_input(
            str(args["task_text"]), str(args["run_at"]), str(args["timezone_name"]),
            str(args.get("recurrence", "once")),
        )
        provider = str(args["provider"])
        if provider not in {"groq", "gemini"}:
            raise ValueError("Unsupported provider.")
        slot = int(args["provider_slot"])
        if not 1 <= slot <= 4:
            raise ValueError("Provider slot must be between 1 and 4.")
        model = str(args["model"]).strip()
        if not model or len(model) > 100:
            raise ValueError("A valid model name is required.")
        lowered = task_text.casefold()
        if any(marker in lowered for marker in ("api_key", "password:", "password=", "secret:", "token:", "otp:")):
            raise ValueError("Do not place credentials or one-time codes in scheduled tasks.")
        schedule_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with database.get_connection() as connection:
            connection.execute(
                """INSERT INTO scheduled_jobs
                   (id, task_text, run_at, timezone_name, recurrence, status, provider,
                    provider_slot, model, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)""",
                (schedule_id, task_text, local_time.isoformat(), zone_name,
                 str(args.get("recurrence", "once")), provider, slot, model, now, now),
            )
            row = connection.execute("SELECT * FROM scheduled_jobs WHERE id=?", (schedule_id,)).fetchone()
        database.record_audit_event("schedule_created", actor="local_user", target=schedule_id,
                                    metadata={"recurrence": row["recurrence"], "timezone": zone_name})
        return dict(row)

    def decide_scheduled_job(args: dict[str, Any]) -> dict:
        decision = str(args["decision"])
        if decision not in {"approved", "rejected"}:
            raise ValueError("Decision must be approved or rejected.")
        status_value = "approved" if decision == "approved" else "cancelled"
        now = datetime.now(timezone.utc).isoformat()
        with database.get_connection() as connection:
            cursor = connection.execute(
                "UPDATE scheduled_jobs SET status=?, updated_at=? WHERE id=? AND status='pending'",
                (status_value, now, str(args["schedule_id"])),
            )
            if cursor.rowcount == 0:
                exists = connection.execute("SELECT 1 FROM scheduled_jobs WHERE id=?", (str(args["schedule_id"]),)).fetchone()
                if not exists:
                    raise LookupError("Schedule not found.")
                raise RuntimeError("Schedule is no longer awaiting a decision.")
            row = connection.execute("SELECT * FROM scheduled_jobs WHERE id=?", (str(args["schedule_id"]),)).fetchone()
        database.record_audit_event("schedule_decided", actor="local_user", target=str(args["schedule_id"]),
                                    metadata={"decision": decision})
        return dict(row)

    def update_schedule_state(args: dict[str, Any], action: str) -> dict:
        transitions = {
            "pause": ("approved", "paused"),
            "resume": ("paused", "approved"),
            "cancel": (("pending", "approved", "paused", "awaiting_confirmation", "interrupted"), "cancelled"),
        }
        expected, target = transitions[action]
        expected_values = expected if isinstance(expected, tuple) else (expected,)
        placeholders = ",".join("?" for _ in expected_values)
        now = datetime.now(timezone.utc).isoformat()
        with database.get_connection() as connection:
            cursor = connection.execute(
                f"UPDATE scheduled_jobs SET status=?, updated_at=? WHERE id=? AND status IN ({placeholders})",
                (target, now, str(args["schedule_id"]), *expected_values),
            )
            if cursor.rowcount == 0:
                exists = connection.execute("SELECT 1 FROM scheduled_jobs WHERE id=?", (str(args["schedule_id"]),)).fetchone()
                if not exists:
                    raise LookupError("Schedule not found.")
                raise RuntimeError("Schedule cannot make that state transition.")
            row = connection.execute("SELECT * FROM scheduled_jobs WHERE id=?", (str(args["schedule_id"]),)).fetchone()
        database.record_audit_event("schedule_state_changed", actor="local_user", target=str(args["schedule_id"]),
                                    metadata={"action": action, "status": target})
        return dict(row)

    def process_due_schedules(_: dict[str, Any]) -> dict:
        now = datetime.now(timezone.utc)
        now_text = now.isoformat()
        due_ids = []
        with database.get_connection() as connection:
            rows = connection.execute(
                "SELECT id, run_at FROM scheduled_jobs WHERE status='approved' ORDER BY run_at LIMIT 100"
            ).fetchall()
            for row in rows:
                if is_due(row["run_at"], now):
                    cursor = connection.execute(
                        "UPDATE scheduled_jobs SET status='awaiting_confirmation', last_triggered_at=?, updated_at=? WHERE id=? AND status='approved'",
                        (now_text, now_text, row["id"]),
                    )
                    if cursor.rowcount:
                        due_ids.append(row["id"])
        for schedule_id in due_ids:
            database.record_audit_event("schedule_due_confirmation_required", actor="scheduler",
                                        target=schedule_id, metadata={"automatic_execution": False})
        return {"due_count": len(due_ids), "schedule_ids": due_ids}

    def run_scheduled_job(args: dict[str, Any]) -> dict:
        schedule_id = str(args["schedule_id"])
        now = datetime.now(timezone.utc).isoformat()
        with database.get_connection() as connection:
            cursor = connection.execute(
                """UPDATE scheduled_jobs SET status='processing', updated_at=?
                   WHERE id=? AND status='awaiting_confirmation'""",
                (now, schedule_id),
            )
            if cursor.rowcount != 1:
                exists = connection.execute("SELECT 1 FROM scheduled_jobs WHERE id=?", (schedule_id,)).fetchone()
                if not exists:
                    raise LookupError("Schedule not found.")
                raise RuntimeError("Schedule is already being processed or no longer awaits confirmation.")
            row = connection.execute("SELECT * FROM scheduled_jobs WHERE id=?", (schedule_id,)).fetchone()
        try:
            plan = create_agent_plan({
                "request": row["task_text"], "provider": row["provider"],
                "slot": row["provider_slot"], "model": row["model"],
            })
            next_time = next_occurrence(row["run_at"], row["recurrence"], row["timezone_name"])
            next_status = "approved" if next_time else "plan_created"
            completed_at = datetime.now(timezone.utc).isoformat()
            with database.get_connection() as connection:
                cursor = connection.execute(
                    """UPDATE scheduled_jobs SET status=?, plan_id=?, run_at=COALESCE(?, run_at),
                       updated_at=? WHERE id=? AND status='processing'""",
                    (next_status, plan["id"], next_time, completed_at, schedule_id),
                )
                if cursor.rowcount != 1:
                    raise RuntimeError("Schedule state changed before confirmed plan was committed.")
                saved = connection.execute("SELECT * FROM scheduled_jobs WHERE id=?", (schedule_id,)).fetchone()
        except Exception:
            with database.get_connection() as connection:
                connection.execute(
                    """UPDATE scheduled_jobs SET status='awaiting_confirmation', updated_at=?
                       WHERE id=? AND status='processing'""",
                    (datetime.now(timezone.utc).isoformat(), schedule_id),
                )
            raise
        database.record_audit_event("scheduled_plan_created", actor="local_user", target=schedule_id,
                                    metadata={"plan_id": plan["id"], "recurrence": row["recurrence"]})
        return {"schedule": dict(saved), "plan": plan}

    add("scheduler", "create", "orchestration", create_scheduled_job)
    add("scheduler", "decide", "orchestration", decide_scheduled_job)
    add("scheduler", "pause", "orchestration", lambda a: update_schedule_state(a, "pause"))
    add("scheduler", "resume", "orchestration", lambda a: update_schedule_state(a, "resume"))
    add("scheduler", "cancel", "orchestration", lambda a: update_schedule_state(a, "cancel"))
    add("scheduler", "process_due", "system_security", process_due_schedules)
    add("scheduler", "run_confirmed", "orchestration", run_scheduled_job)

    # Explicit user-triggered speech operations. Stop remains available during Emergency Stop.
    add("voice", "list_voices", "pc_operator", lambda _: voice.list_installed_voices())
    add("voice", "transcribe", "pc_operator", lambda a: voice.transcribe_audio(
        str(a["audio_base64"]), str(a.get("provider", "groq")), int(a.get("slot", 1)),
        str(a.get("model", "whisper-large-v3-turbo")), a.get("language"),
    ))
    add("voice", "speak", "pc_operator", lambda a: voice.speak_text(
        str(a["text"]), a.get("voice_name"),
    ))
    add("voice", "stop", "pc_operator", lambda _: voice.stop_speech())

    # Read-only hardware and resource inventory.
    add("system", "read_hardware_inventory", "system_security", lambda _: pc_scanner.scan_pc())
    add("system", "read_resource_usage", "system_security", lambda _: resource_manager.build_resource_status())
    add("processes", "list_ai_army_processes", "system_security", lambda _: process_manager.list_ai_army_processes())
    add("processes", "inspect_process", "system_security", lambda a: process_manager.inspect_process(int(a["pid"])))
