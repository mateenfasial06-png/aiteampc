from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
from uuid import UUID, uuid4

import os

from fastapi import FastAPI, HTTPException, Response, status, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from .providers import provider_status, save_provider_key, test_provider, chat_completion, analyze_image
from .orchestration import generate_plan
from . import desktop_control, browser_operator, development_tools, workspace, file_editor, terminal_runner, run_engine
from fastapi.middleware.cors import CORSMiddleware

from .agents import get_agents, get_agent_ids
from .config import APP_HOST, APP_PORT, DATA_DIR
from .pc_scanner import scan_pc
from .resource_manager import build_resource_status
from .database import get_connection, initialize_database, record_audit_event
from .safety import activate_emergency_stop, clear_emergency_stop, get_system_state, require_emergency_stop_inactive
from .skill_loader import get_agent_skill, list_agent_skills
from .schemas import AgentRead, HealthRead, TaskCreate, TaskRead, TaskUpdate, MemoryCreate, MemoryUpdate, MemoryRead, ToolProposalCreate, ToolApprovalDecision, ToolApprovalRead, AgentPlanCreate, AgentPlanDecision, AgentPlanRead, AgentToolRequestCreate, AgentToolRequestDecision
from .session_security import validate_local_session
from core.runtime.application import CoreApplication
from core.memory.store import MemoryStore

@asynccontextmanager
async def lifespan(application: FastAPI):
    initialize_database()
    run_engine.recover_interrupted_runs()
    core = CoreApplication.create(max_workers=1)
    persisted_state = get_system_state()
    core.policy.set_emergency_stop(persisted_state["emergency_stop"])
    if persisted_state["emergency_stop"]:
        run_engine.latch_emergency_stop()
    application.state.core = core
    run_engine.configure_delegation_authorizer(core.authorize_agent_work)
    run_engine.configure_tool_request_submitter(_submit_agent_tool_request)
    try:
        yield
    finally:
        core.shutdown()
        run_engine.cancel_all_runs()


app = FastAPI(
    lifespan=lifespan,
    title="AI Army API",
    version="0.1.0",
    description=(
        "Local-only API for agent profiles, workspace inspection and opt-in Windows desktop actions. "
        "Autonomous planning and general-purpose task execution are still under development."
    ),
)

# Restrict browser origins to local development addresses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "PUT"],
    allow_headers=["Content-Type", "X-AI-Army-Session"],
)


@app.middleware("http")
async def require_local_session(request: Request, call_next):
    # Health is intentionally public so the launcher can detect startup.
    if request.url.path == "/api/v1/health" or request.method == "OPTIONS":
        return await call_next(request)

    # CI uses an explicit test-only bypass; the launcher never sets this flag.
    if os.getenv("AI_ARMY_TEST_MODE") == "1":
        return await call_next(request)

    accepted, reason = validate_local_session(
        request.headers.get("x-ai-army-session", ""),
        os.getenv("AI_ARMY_SESSION_TOKEN", ""),
        request.headers.get("origin"),
    )
    if not accepted:
        if reason == "session_unavailable":
            return JSONResponse(
                status_code=503,
                content={"detail": "No local session is configured. Start AI Army with main.py."},
            )
        status_code = 403 if reason == "origin_not_allowed" else 401
        return JSONResponse(status_code=status_code, content={"detail": "Local session validation failed."})
    return await call_next(request)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def require_actions_unlocked(action: str) -> None:
    """Fail closed for legacy direct-action routes until registry migration is complete."""
    try:
        require_emergency_stop_inactive(action)
    except PermissionError as exc:
        raise HTTPException(status_code=423, detail=str(exc)) from exc




@app.get("/api/v1/health", response_model=HealthRead, tags=["system"])
def health() -> HealthRead:
    with get_connection() as connection:
        connection.execute("SELECT 1").fetchone()
    state = get_system_state()
    return HealthRead(
        status="ok",
        service="ai-army-api",
        database="connected",
        automation_enabled=state["automation_enabled"],
        emergency_stop=state["emergency_stop"],
    )


@app.post("/api/v1/core/approvals", tags=["tools"])
def issue_core_tool_approval(payload: CoreToolRequestPayload) -> dict:
    core = getattr(app.state, "core", None)
    if core is None:
        raise HTTPException(status_code=503, detail="Shared core is not initialized.")
    encoded = json.dumps(payload.arguments, ensure_ascii=False, separators=(",", ":"), default=str)
    if len(encoded) > 16000:
        raise HTTPException(status_code=413, detail="Tool arguments exceed 16 KB.")
    entry = next((item for item in core.tools.describe()
                  if item["tool"] == payload.tool_name and item["action"] == payload.action), None)
    if entry is None:
        raise HTTPException(status_code=404, detail="Tool action is not registered.")
    decision = core.policy.evaluate(payload.agent_id, entry["permission_profile"], payload.action)
    if not decision.requires_approval:
        raise HTTPException(status_code=409, detail=decision.reason or "This action does not require an approval ticket.")
    from core.contracts import ToolRequest
    request = ToolRequest(payload.tool_name, payload.action, payload.arguments,
                          payload.agent_id, payload.task_id)
    ticket = core.tools.approvals.issue_after_user_confirmation(request)
    record_audit_event("core_tool_approval_issued", actor="local_user",
                       target=f"{payload.tool_name}.{payload.action}",
                       metadata={"agent_id": payload.agent_id, "task_id": payload.task_id or ""})
    return {"approval_id": ticket, "expires_in_seconds": core.tools.approvals.ttl_seconds,
            "tool": payload.tool_name, "action": payload.action}


@app.post("/api/v1/core/execute", tags=["tools"])
def execute_core_tool(payload: CoreToolExecutePayload) -> dict:
    # The sole model/tool emergency-stop action is routed through the same
    # durable coordinator as the dashboard control; it remains callable while stopped.
    if payload.tool_name == "system" and payload.action == "emergency_stop":
        if payload.agent_id != "orion":
            raise HTTPException(status_code=403, detail="Only ORION may request the system Emergency Stop tool action.")
        result = emergency_stop()
        return {"ok": True, "tool": "system", "action": "emergency_stop", "output": result, "error": ""}
    require_actions_unlocked("Core tool execution")
    core = getattr(app.state, "core", None)
    if core is None:
        raise HTTPException(status_code=503, detail="Shared core is not initialized.")
    encoded = json.dumps(payload.arguments, ensure_ascii=False, separators=(",", ":"), default=str)
    if len(encoded) > 16000:
        raise HTTPException(status_code=413, detail="Tool arguments exceed 16 KB.")
    from core.contracts import ToolRequest
    request = ToolRequest(payload.tool_name, payload.action, payload.arguments,
                          payload.agent_id, payload.task_id, payload.approval_id)
    result = core.tools.execute(request)
    record_audit_event("core_tool_executed", actor=payload.agent_id,
                       target=f"{payload.tool_name}.{payload.action}",
                       outcome="success" if result.ok else "denied",
                       metadata={"task_id": payload.task_id or "", "error": result.error[:300]})
    return {"ok": result.ok, "tool": result.tool_name, "action": result.action,
            "output": result.output, "error": result.error,
            "started_at": result.started_at, "finished_at": result.finished_at}


@app.get("/api/v1/core/status", tags=["system"])
def core_status() -> dict:
    core = getattr(app.state, "core", None)
    if core is None:
        raise HTTPException(status_code=503, detail="Shared core is not initialized.")
    return {
        "initialized": True,
        "agents": sorted(core.agents.keys()),
        "declared_capabilities": sorted(core.declared_tools.keys()),
        "model_routing": core.model_routing,
        "registered_actions": core.tools.describe(),
        "agent_permission_profiles": {
            agent_id: core.authorize_agent_work(agent_id)
            for agent_id in sorted(core.agents)
        } if not core.policy.emergency_stop else {
            agent_id: {
                "agent_id": agent_id,
                "permission_profile": profile["permissions_profile"],
                "execution_mode": "blocked_by_emergency_stop",
                "tool_execution_enabled": False,
            }
            for agent_id, profile in core.agents.items()
        },
        "emergency_stop": core.policy.emergency_stop,
        "runtime_workers": 1,
        "external_app_api_connectors": False,
    }


@app.get("/api/v1/memory/scoped", tags=["memory"])
def list_scoped_memory(agent_id: str = "user", limit: int = 200) -> list[dict]:
    if agent_id != "user" and agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    try:
        return MemoryStore().list_for_agent(agent_id, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/memory/scoped", status_code=status.HTTP_201_CREATED, tags=["memory"])
def create_scoped_memory(payload: ScopedMemoryCreatePayload) -> dict:
    try:
        return MemoryStore().create(
            scope=payload.scope, content=payload.content, actor_agent_id="user",
            owner_agent_id=payload.owner_agent_id, project_id=payload.project_id,
            category=payload.category, source_type=payload.source_type, source_ref=payload.source_ref,
        )
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.patch("/api/v1/memory/scoped/{memory_id}", tags=["memory"])
def update_scoped_memory(memory_id: str, payload: ScopedMemoryUpdatePayload) -> dict:
    try:
        return MemoryStore().update(memory_id, payload.content, actor_agent_id="user")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.delete("/api/v1/memory/scoped/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["memory"])
def delete_scoped_memory(memory_id: str) -> Response:
    try:
        MemoryStore().delete(memory_id, actor_agent_id="user")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/v1/skills", tags=["skills"])
def list_skills() -> list[dict]:
    return list_agent_skills()


@app.get("/api/v1/agents", response_model=list[AgentRead], tags=["agents"])
def list_agents() -> list[AgentRead]:
    return [AgentRead(**agent) for agent in get_agents()]




@app.get("/api/v1/plans", response_model=list[AgentPlanRead], tags=["orchestration"])
def list_agent_plans() -> list[AgentPlanRead]:
    with get_connection() as connection:
        rows = connection.execute("SELECT * FROM agent_plans ORDER BY created_at DESC LIMIT 100").fetchall()
    return [
        AgentPlanRead(
            id=row["id"], request=row["request"], provider=row["provider"], model=row["model"],
            plan=json.loads(row["plan_json"]), status=row["status"],
            created_at=row["created_at"], decided_at=row["decided_at"],
        )
        for row in rows
    ]


@app.post("/api/v1/plans", response_model=AgentPlanRead, status_code=status.HTTP_201_CREATED, tags=["orchestration"])
def create_agent_plan(payload: AgentPlanCreate) -> AgentPlanRead:
    require_actions_unlocked("Agent planning")
    request_text = payload.request.strip()
    if not request_text:
        raise HTTPException(status_code=422, detail="Plan request cannot be blank.")
    lowered = request_text.casefold()
    if any(marker in lowered for marker in ("api_key", "api key:", "password:", "password=", "secret:", "secret=", "token:", "otp:", "one-time code", "-----begin private key-----")):
        raise HTTPException(status_code=422, detail="Do not send credentials or one-time codes to the planning model.")
    try:
        steps = generate_plan(payload.provider, payload.slot, payload.model, request_text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="FALCON planning request failed. Check provider, model and network.") from exc
    core = getattr(app.state, "core", None)
    if core is None:
        raise HTTPException(status_code=503, detail="Shared core is not initialized.")
    try:
        for step in steps:
            core.authorize_agent_work(step["agent_id"])
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    now = now_iso()
    plan_id = str(uuid4())
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO agent_plans(id, request, provider, model, plan_json, status, created_at, provider_slot)
               VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)""",
            (plan_id, request_text, payload.provider, payload.model, json.dumps(steps, ensure_ascii=False), now, payload.slot),
        )
    record_audit_event("agent_plan_created", actor="falcon", target=plan_id,
                       outcome="success", metadata={"step_count": len(steps), "provider": payload.provider})
    return AgentPlanRead(
        id=plan_id, request=request_text, provider=payload.provider, model=payload.model,
        plan=steps, status="pending", created_at=now, decided_at=None,
    )


@app.post("/api/v1/plans/{plan_id}/decision", response_model=AgentPlanRead, tags=["orchestration"])
def decide_agent_plan(plan_id: str, payload: AgentPlanDecision) -> AgentPlanRead:
    now = now_iso()
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE agent_plans SET status=?, decided_at=? WHERE id=? AND status='pending'",
            (payload.decision, now, plan_id),
        )
        if cursor.rowcount == 0:
            exists = connection.execute("SELECT 1 FROM agent_plans WHERE id=?", (plan_id,)).fetchone()
            if not exists:
                raise HTTPException(status_code=404, detail="Plan not found.")
            raise HTTPException(status_code=409, detail="This plan has already been decided.")
        row = connection.execute("SELECT * FROM agent_plans WHERE id=?", (plan_id,)).fetchone()
    record_audit_event("agent_plan_decided", actor="local_user", target=plan_id,
                       outcome="success", metadata={"decision": payload.decision})
    return AgentPlanRead(
        id=row["id"], request=row["request"], provider=row["provider"], model=row["model"],
        plan=json.loads(row["plan_json"]), status=row["status"],
        created_at=row["created_at"], decided_at=row["decided_at"],
    )


@app.post("/api/v1/plans/{plan_id}/enqueue", tags=["orchestration"])
def enqueue_approved_plan(plan_id: str) -> dict:
    require_actions_unlocked("Queueing an approved plan")
    """Create a durable, dependency-ordered run from an approved plan; never executes it."""
    try:
        run_engine.ensure_accepting_runs()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    now = now_iso()
    run_id = str(uuid4())
    with get_connection() as connection:
        plan = connection.execute("SELECT * FROM agent_plans WHERE id=?", (plan_id,)).fetchone()
        if not plan:
            raise HTTPException(status_code=404, detail="Plan not found.")
        if plan["status"] != "approved":
            raise HTTPException(status_code=409, detail="Only an approved plan can be queued.")
        if connection.execute("SELECT 1 FROM task_runs WHERE plan_id=?", (plan_id,)).fetchone():
            raise HTTPException(status_code=409, detail="This plan already has a task run.")
        steps = json.loads(plan["plan_json"])
        if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
            raise HTTPException(status_code=422, detail="Saved plan is invalid.")
        core = getattr(app.state, "core", None)
        if core is None:
            raise HTTPException(status_code=503, detail="Shared core is not initialized.")
        try:
            for step in steps:
                if not isinstance(step, dict) or not isinstance(step.get("agent_id"), str):
                    raise PermissionError("Saved plan contains an invalid agent assignment.")
                core.authorize_agent_work(step["agent_id"])
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        connection.execute("INSERT INTO task_runs(id, plan_id, status, created_at, updated_at) VALUES (?, ?, 'queued', ?, ?)", (run_id, plan_id, now, now))
        previous_id = None
        for index, step in enumerate(steps):
            step_id = str(uuid4())
            connection.execute(
                """INSERT INTO run_steps
                   (id, run_id, step_index, title, agent_id, objective, status, depends_on_step_id, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (step_id, run_id, index, step["title"], step["agent_id"], step["objective"],
                 "queued" if index == 0 else "blocked", previous_id, now, now),
            )
            previous_id = step_id
    record_audit_event("agent_plan_enqueued", actor="local_user", target=run_id,
                       outcome="success", metadata={"plan_id": plan_id, "step_count": len(steps)})
    return get_task_run(run_id)


def get_task_run(run_id: str) -> dict:
    with get_connection() as connection:
        run = connection.execute("SELECT * FROM task_runs WHERE id=?", (run_id,)).fetchone()
        if not run:
            raise HTTPException(status_code=404, detail="Task run not found.")
        steps = connection.execute("SELECT * FROM run_steps WHERE run_id=? ORDER BY step_index", (run_id,)).fetchall()
        handoff = connection.execute("SELECT * FROM run_handoffs WHERE run_id=?", (run_id,)).fetchone()
    return {"id": run["id"], "plan_id": run["plan_id"], "status": run["status"],
            "created_at": run["created_at"], "updated_at": run["updated_at"],
            "started_at": run["started_at"], "finished_at": run["finished_at"],
            "handoff": dict(handoff) if handoff else None,
            "steps": [dict(step) for step in steps]}


@app.get("/api/v1/runs", tags=["orchestration"])
def list_task_runs() -> list[dict]:
    with get_connection() as connection:
        ids = connection.execute("SELECT id FROM task_runs ORDER BY created_at DESC LIMIT 100").fetchall()
    return [get_task_run(row["id"]) for row in ids]


@app.post("/api/v1/runs/{run_id}/start", tags=["orchestration"])
def start_task_run(run_id: str) -> dict:
    require_actions_unlocked("Starting a task run")
    try:
        return run_engine.start_run(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/runs/{run_id}/resume", tags=["orchestration"])
def resume_task_run(run_id: str) -> dict:
    require_actions_unlocked("Resuming a FALCON run")
    try:
        return run_engine.resume_run(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/runs/{run_id}/cancel", tags=["orchestration"])
def cancel_task_run(run_id: str) -> dict:
    try:
        return run_engine.cancel_run(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/tasks", response_model=list[TaskRead], tags=["tasks"])
def list_tasks() -> list[TaskRead]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC"
        ).fetchall()
    return [TaskRead(**dict(row)) for row in rows]


@app.post(
    "/api/v1/tasks",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    tags=["tasks"],
)
def create_task(payload: TaskCreate) -> TaskRead:
    if payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")

    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Task title cannot be blank.")

    now = now_iso()
    task = {
        "id": str(uuid4()),
        "title": title,
        "agent_id": payload.agent_id,
        "status": "queued",
        "created_at": now,
        "updated_at": now,
    }
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO tasks
               (id, title, agent_id, status, created_at, updated_at)
               VALUES (:id, :title, :agent_id, :status, :created_at, :updated_at)""",
            task,
        )
    return TaskRead(**task)


@app.patch("/api/v1/tasks/{task_id}", response_model=TaskRead, tags=["tasks"])
def update_task(task_id: str, payload: TaskUpdate) -> TaskRead:
    now = now_iso()
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
            (payload.status, now, task_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found.")
        row = connection.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return TaskRead(**dict(row))


@app.delete("/api/v1/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["tasks"])
def delete_task(task_id: str) -> Response:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Task not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/v1/system/resources", tags=["system"])
def resource_status() -> dict:
    """Return live telemetry and conservative recommended workload limits."""
    saved_scan = None
    report_path = DATA_DIR / "pc_scan_latest.json"
    if report_path.exists():
        try:
            saved_scan = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            saved_scan = None
    return build_resource_status(saved_scan)


@app.post("/api/v1/system/pc-scan", tags=["system"])
def run_pc_scan() -> dict:
    """Run a user-triggered, read-only inventory and save it locally."""
    report = scan_pc()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    report_path = DATA_DIR / "pc_scan_latest.json"
    temporary_path = DATA_DIR / "pc_scan_latest.json.tmp"
    temporary_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_path.replace(report_path)
    return report


@app.post("/api/v1/system/emergency-stop", tags=["system"])
def emergency_stop() -> dict[str, bool | str]:
    desktop_control.disable()
    terminal_runner.cancel_all()
    run_engine.latch_emergency_stop()
    run_engine.cancel_all_runs()
    core = getattr(app.state, "core", None)
    if core is not None:
        core.emergency_stop()
    state = activate_emergency_stop()
    record_audit_event("emergency_stop_activated", actor="local_user", outcome="success")
    return {"message": "Emergency stop activated.", **state}


class EmergencyStopResetPayload(BaseModel):
    confirm: bool = Field(default=False)


@app.post("/api/v1/system/emergency-stop/reset", tags=["system"])
def reset_emergency_stop(payload: EmergencyStopResetPayload) -> dict:
    """Explicit owner reset; automation and desktop remain disabled afterwards."""
    if payload.confirm is not True:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required to reset Emergency Stop.")
    try:
        terminal_runner.reset_cancel_lock()
        run_engine.reset_emergency_stop_latch()
        core = getattr(app.state, "core", None)
        if core is not None:
            core.reset_emergency_stop()
        state = clear_emergency_stop()
        desktop_control.disable()
        record_audit_event("emergency_stop_reset", actor="local_user", outcome="success",
                           metadata={"automation_enabled": False, "desktop_enabled": False})
        return {"message": "Emergency Stop reset. Automation and desktop remain disabled; enable the desktop operator separately.", **state}
    except RuntimeError as exc:
        # Any partial reset failure restores the persistent and in-memory stop gates.
        state = activate_emergency_stop()
        terminal_runner.cancel_all()
        run_engine.latch_emergency_stop()
        core = getattr(app.state, "core", None)
        if core is not None:
            core.emergency_stop()
        raise HTTPException(status_code=409, detail=str(exc)) from exc






class BrowserVisionPayload(BaseModel):
    prompt: str = Field(default="Identify the visible page's main purpose and clearly visible interactive controls.", min_length=1, max_length=2000)
    slot: int = Field(default=1, ge=1, le=4)
    model: str = Field(default="gemini-2.5-flash", min_length=1, max_length=100)

class BrowserVisionTargetClickPayload(BaseModel):
    vision_token: str = Field(min_length=32, max_length=64, pattern="^[a-f0-9]{32}$")
    target_index: int = Field(ge=0, le=11)


class BrowserWorkflowStepPayload(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=80)
    purpose: str = Field(min_length=1, max_length=240)


class BrowserWorkflowPayload(BaseModel):
    steps: list[BrowserWorkflowStepPayload] = Field(max_length=5)


class BrowserWorkflowEventPayload(BaseModel):
    step_id: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=80)
    event_type: str = Field(pattern="^(queued|clicked|blocked|cleared)$")
    detail: str = Field(default="", max_length=500)


class CoreToolRequestPayload(BaseModel):
    tool_name: str = Field(min_length=1, max_length=80)
    action: str = Field(min_length=1, max_length=80)
    arguments: dict = Field(default_factory=dict)
    agent_id: str = Field(default="maximus", min_length=2, max_length=40)
    task_id: str | None = Field(default=None, max_length=80)


class CoreToolExecutePayload(CoreToolRequestPayload):
    approval_id: str | None = Field(default=None, min_length=32, max_length=64)


class ScopedMemoryCreatePayload(BaseModel):
    scope: str = Field(pattern="^(user|agent_private|team_shared|project|knowledge)$")
    content: str = Field(min_length=1, max_length=12000)
    owner_agent_id: str = Field(default="", max_length=40)
    project_id: str = Field(default="", max_length=80)
    category: str = Field(default="fact", max_length=80)
    source_type: str = Field(default="user", max_length=80)
    source_ref: str = Field(default="", max_length=1000)


class ScopedMemoryUpdatePayload(BaseModel):
    content: str = Field(min_length=1, max_length=12000)


class DesktopClickPayload(BaseModel):
    x: int = Field(ge=0, le=20000)
    y: int = Field(ge=0, le=20000)
    button: str = Field(default="left", pattern="^(left|right)$")
    clicks: int = Field(default=1, ge=1, le=2)

class DesktopMovePayload(BaseModel):
    x: int = Field(ge=0, le=20000)
    y: int = Field(ge=0, le=20000)

class DesktopTypePayload(BaseModel):
    text: str = Field(min_length=1, max_length=4000)

class DesktopPressPayload(BaseModel):
    key: str = Field(min_length=1, max_length=20)

class DesktopHotkeyPayload(BaseModel):
    keys: list[str] = Field(min_length=2, max_length=3)

class DesktopScrollPayload(BaseModel):
    amount: int = Field(ge=-10, le=10)

class DesktopWindowFocusPayload(BaseModel):
    window_id: str = Field(min_length=1, max_length=20, pattern="^[0-9]+$")

class DesktopOpenWebsitePayload(BaseModel):
    url: str = Field(min_length=8, max_length=2048)

class DevelopmentToolLaunchPayload(BaseModel):
    tool_id: str = Field(min_length=16, max_length=16, pattern="^[a-f0-9]{16}$")

class WorkspaceReadPayload(BaseModel):
    path: str = Field(min_length=1, max_length=500)

class WorkspaceEditPayload(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=200000)

class WorkspaceChangeDecisionPayload(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")

class TerminalCommandProposalPayload(BaseModel):
    command_id: str = Field(min_length=1, max_length=40)

class TerminalCommandDecisionPayload(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")

@app.get("/api/v1/workspace", tags=["workspace"])
def get_workspace() -> dict:
    return workspace.current_workspace()


@app.post("/api/v1/workspace/select", tags=["workspace"])
def select_workspace() -> dict:
    try:
        return workspace.select_workspace_dialog()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Could not open the Windows folder picker.") from exc


@app.get("/api/v1/workspace/files", tags=["workspace"])
def get_workspace_files() -> dict:
    try:
        return workspace.list_workspace_files()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/workspace/read", tags=["workspace"])
def read_workspace_file(payload: WorkspaceReadPayload) -> dict:
    try:
        return workspace.read_workspace_text(payload.path)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/workspace/propose-edit", tags=["workspace"])
def propose_workspace_edit(payload: WorkspaceEditPayload) -> dict:
    try:
        return file_editor.propose_edit(payload.path, payload.content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/workspace/changes", tags=["workspace"])
def list_workspace_changes(status_filter: str | None = None) -> list[dict]:
    try:
        return file_editor.list_changes(status_filter)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/workspace/changes/{change_id}/decision", tags=["workspace"])
def decide_workspace_change(change_id: str, payload: WorkspaceChangeDecisionPayload) -> dict:
    try:
        result = file_editor.decide_change(change_id, payload.decision)
        record_audit_event("workspace_change_decided", actor="local_user", target=change_id,
                           outcome="success", metadata={"decision": payload.decision, "new_hash": result["new_hash"]})
        return result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/workspace/changes/{change_id}/apply", tags=["workspace"])
def apply_workspace_change(change_id: str) -> dict:
    require_actions_unlocked("Applying a workspace edit")
    try:
        result = file_editor.apply_change(change_id)
        record_audit_event("workspace_file_applied", actor="local_user", target=change_id,
                           outcome="success", metadata={"path": result["path"], "backup_id": result["backup_id"]})
        return result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/workspace/changes/{change_id}/propose-restore", tags=["workspace"])
def propose_workspace_restore(change_id: str) -> dict:
    try:
        return file_editor.propose_restore(change_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/terminal/commands", tags=["terminal"])
def list_terminal_commands() -> list[dict]:
    return terminal_runner.list_commands()


@app.post("/api/v1/terminal/propose", tags=["terminal"])
def propose_terminal_command(payload: TerminalCommandProposalPayload) -> dict:
    try:
        return terminal_runner.propose_command(payload.command_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/terminal/commands/{command_id}/decision", tags=["terminal"])
def decide_terminal_command(command_id: str, payload: TerminalCommandDecisionPayload) -> dict:
    try:
        result = terminal_runner.decide_command(command_id, payload.decision)
        record_audit_event("terminal_command_decided", actor="local_user", target=command_id,
                           outcome="success", metadata={"decision": payload.decision})
        return result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/terminal/commands/{command_id}/run", tags=["terminal"])
def run_terminal_command(command_id: str) -> dict:
    require_actions_unlocked("Running a terminal command")
    try:
        result = terminal_runner.run_command(command_id)
        record_audit_event("terminal_command_finished", actor="local_user", target=command_id,
                           outcome="success" if result["status"] == "completed" else "failure",
                           metadata={"status": result["status"], "exit_code": result["exit_code"]})
        return result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Could not run the approved command.") from exc


@app.post("/api/v1/terminal/cancel", tags=["terminal"])
def cancel_terminal_commands() -> dict:
    terminal_runner.cancel_all()
    return {"cancelled": True}


@app.get("/api/v1/development-tools", tags=["development"])
def get_development_tools() -> dict:
    return development_tools.scan_development_tools()


@app.post("/api/v1/development-tools/launch", tags=["development"])
def launch_development_tool(payload: DevelopmentToolLaunchPayload) -> dict:
    require_actions_unlocked("Launching a development application")
    try:
        selected = workspace.current_workspace()
        folder = selected["workspace"]["path"] if selected["selected"] else None
        result = development_tools.launch_development_tool(payload.tool_id, folder)
        if result.get("workspace_opened"):
            record_audit_event("development_workspace_opened", actor="local_user",
                               target=payload.tool_id, outcome="success")
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Could not launch the selected coding editor.") from exc


# Local desktop operator: disabled at every backend start; user must enable it in the PC dashboard.
@app.get("/api/v1/desktop/status", tags=["desktop"])
def desktop_status() -> dict:
    return desktop_control.status()


@app.post("/api/v1/desktop/enable", tags=["desktop"])
def desktop_enable() -> dict:
    try:
        require_emergency_stop_inactive("Desktop operator enable")
        result = desktop_control.enable()
        record_audit_event("core_operator_enabled", actor="local_user", outcome="success")
        return result
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/v1/desktop/disable", tags=["desktop"])
def desktop_disable() -> dict:
    return desktop_control.disable()


@app.post("/api/v1/desktop/open-website", tags=["desktop"])
def desktop_open_website(payload: DesktopOpenWebsitePayload) -> dict:
    require_actions_unlocked("Opening a website")
    try:
        result = desktop_control.open_secure_website(payload.url)
        record_audit_event("desktop_website_opened", actor="local_user", target=result["host"],
                           outcome="success")
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/desktop/windows", tags=["desktop"])
def desktop_windows() -> dict:
    try:
        return desktop_control.list_windows()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/focus", tags=["desktop"])
def desktop_focus_window(payload: DesktopWindowFocusPayload) -> dict:
    require_actions_unlocked("Focusing a desktop window")
    try:
        result = desktop_control.focus_window(payload.window_id)
        record_audit_event("desktop_window_focused", actor="local_user", target=payload.window_id,
                           outcome="success", metadata={"title": result["title"][:120]})
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/desktop/foreground-window", tags=["desktop"])
def desktop_foreground_window() -> dict:
    try:
        return desktop_control.foreground_window()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/screenshot", tags=["desktop"])
def desktop_screenshot() -> dict:
    require_actions_unlocked("Desktop screenshot")
    try:
        return desktop_control.screenshot()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/move", tags=["desktop"])
def desktop_move(payload: DesktopMovePayload) -> dict:
    require_actions_unlocked("Desktop mouse movement")
    try:
        return desktop_control.move(payload.x, payload.y)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/click", tags=["desktop"])
def desktop_click(payload: DesktopClickPayload) -> dict:
    require_actions_unlocked("Desktop mouse click")
    try:
        return desktop_control.click(payload.x, payload.y, payload.button, payload.clicks)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/type", tags=["desktop"])
def desktop_type(payload: DesktopTypePayload) -> dict:
    require_actions_unlocked("Desktop keyboard typing")
    try:
        return desktop_control.type_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/press", tags=["desktop"])
def desktop_press(payload: DesktopPressPayload) -> dict:
    require_actions_unlocked("Desktop key press")
    try:
        return desktop_control.press(payload.key)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/hotkey", tags=["desktop"])
def desktop_hotkey(payload: DesktopHotkeyPayload) -> dict:
    require_actions_unlocked("Desktop keyboard shortcut")
    try:
        return desktop_control.hotkey(payload.keys)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/desktop/scroll", tags=["desktop"])
def desktop_scroll(payload: DesktopScrollPayload) -> dict:
    require_actions_unlocked("Desktop scrolling")
    try:
        return desktop_control.scroll(payload.amount)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


# Tool catalogue is capability metadata only. No tool executor is registered yet.
TOOL_CATALOGUE = [
    {"id": "ares_web_research", "name": "Web research", "agent_id": "ares", "description": "Search public web sources and collect citations.", "status": "not_connected"},
    {"id": "ares_source_verification", "name": "Source verification", "agent_id": "ares", "description": "Cross-check claims against independent sources.", "status": "not_connected"},
    {"id": "axel_browser_repo_workflow", "name": "GitHub browser workflow", "agent_id": "axel", "description": "Use the owner’s signed-in browser session; no GitHub API token or connector.", "status": "manual_browser"},
    {"id": "axel_code_change", "name": "Code change proposal", "agent_id": "axel", "description": "Prepare a reviewed patch proposal; does not commit changes.", "status": "not_connected"},
    {"id": "axel_test_runner", "name": "Local test runner", "agent_id": "axel", "description": "Run project tests in the user's local workspace.", "status": "not_connected"},
    {"id": "blaze_pc_scan", "name": "Read-only PC inventory", "agent_id": "blaze", "description": "Use the separately available user-triggered PC scanner.", "status": "available_read_only"},
    {"id": "blaze_desktop_control", "name": "Keyboard, mouse and screen control", "agent_id": "blaze", "description": "Opt-in local Windows desktop control; disabled until owner enables it.", "status": "available_opt_in"},
    {"id": "axel_editor_discovery", "name": "Universal coding editor discovery", "agent_id": "axel", "description": "Find supported coding editors installed on this PC.", "status": "available_read_only"},
    {"id": "axel_editor_launcher", "name": "Launch discovered coding editor", "agent_id": "axel", "description": "Launch only a coding editor found by the local read-only scanner.", "status": "available_opt_in"},
    {"id": "blaze_workspace_files", "name": "Approved workspace files", "agent_id": "blaze", "description": "Read-only inspection of the folder explicitly selected by the user.", "status": "available_opt_in"},
    {"id": "blaze_browser", "name": "Browser navigation", "agent_id": "blaze", "description": "Navigate websites with explicit permission and action logging.", "status": "not_connected"},
]
ALLOWED_TOOL_IDS = {item["id"] for item in TOOL_CATALOGUE}


@app.get("/api/v1/tools/catalogue", tags=["tools"])
def tool_catalogue() -> list[dict]:
    items = [dict(item) for item in TOOL_CATALOGUE]
    desktop_state = desktop_control.status()
    workspace_state = workspace.current_workspace()
    for item in items:
        if item["id"] == "blaze_desktop_control":
            item["status"] = "enabled" if desktop_state["enabled"] else "available_opt_in"
        if item["id"] == "blaze_workspace_files":
            item["status"] = "enabled" if workspace_state["selected"] else "available_opt_in"
    return items


def _submit_agent_tool_request(
    agent_id: str, tool_name: str, action: str, summary: str,
    arguments: dict, task_id: str | None = None, source_step_id: str | None = None,
) -> dict:
    core = getattr(app.state, "core", None)
    if core is None:
        raise RuntimeError("Shared core is not initialized.")
    if agent_id not in get_agent_ids():
        raise ValueError("Unknown agent identity.")
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")
    encoded = json.dumps(arguments, ensure_ascii=False, separators=(",", ":"), default=str)
    if len(encoded) > 16000:
        raise ValueError("Tool arguments exceed 16 KB.")
    entry = next((item for item in core.tools.describe()
                  if item["tool"] == tool_name and item["action"] == action), None)
    if entry is None:
        raise ValueError("Tool action is not registered.")
    core.authorize_agent_work(agent_id)
    decision = core.policy.evaluate(agent_id, entry["permission_profile"], action)
    if not decision.allowed and not decision.requires_approval:
        raise PermissionError(decision.reason or "Agent is not permitted to request this action.")
    clean_summary = summary.strip() if isinstance(summary, str) else ""
    if not clean_summary or len(clean_summary) > 240:
        raise ValueError("Request summary must contain 1–240 characters.")
    request_id = str(uuid4())
    created_at = now_iso()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO agent_tool_requests
               (id, agent_id, tool_name, action, summary, arguments_json, task_id, source_step_id,
                status, execution_status, result_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', 'pending', '{}', ?)""",
            (request_id, agent_id, tool_name, action, clean_summary, encoded,
             task_id or "", source_step_id or "", created_at),
        )
    record_audit_event("agent_tool_request_created", actor=agent_id, target=request_id,
                       metadata={"tool": tool_name, "action": action, "task_id": task_id or "", "source_step_id": source_step_id or ""})
    return {"id": request_id, "agent_id": agent_id, "tool_name": tool_name, "action": action,
            "summary": clean_summary, "arguments": arguments, "task_id": task_id or "", "source_step_id": source_step_id or "",
            "status": "pending", "execution_status": "pending", "created_at": created_at,
            "decided_at": None, "executed_at": None, "result": {}}


def _refresh_run_handoff(source_step_id: str | None) -> None:
    """Mark a paused run ready only after every request from its step is terminal."""
    if not source_step_id:
        return
    now = now_iso()
    with get_connection() as connection:
        handoff = connection.execute(
            "SELECT run_id FROM run_handoffs WHERE source_step_id=? AND status='waiting'",
            (source_step_id,),
        ).fetchone()
        if not handoff:
            return
        unresolved = connection.execute(
            """SELECT COUNT(*) AS total FROM agent_tool_requests
               WHERE source_step_id=? AND (
                   status='pending' OR
                   (status='approved' AND execution_status IN ('pending','executing'))
               )""",
            (source_step_id,),
        ).fetchone()["total"]
        if unresolved == 0:
            connection.execute(
                "UPDATE run_handoffs SET status='ready', updated_at=? WHERE run_id=? AND status='waiting'",
                (now, handoff["run_id"]),
            )
            record_audit_event("task_run_approval_handoff_ready", actor="system",
                               target=handoff["run_id"], outcome="success",
                               metadata={"source_step_id": source_step_id})


@app.post("/api/v1/agent-tool-requests", status_code=status.HTTP_201_CREATED, tags=["agent-tool-requests"])
def create_agent_tool_request(payload: AgentToolRequestCreate) -> dict:
    try:
        return _submit_agent_tool_request(
            payload.agent_id, payload.tool_name, payload.action, payload.summary,
            payload.arguments, payload.task_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/v1/agent-tool-requests", tags=["agent-tool-requests"])
def list_agent_tool_requests(status_filter: str | None = None) -> list[dict]:
    if status_filter and status_filter not in {"pending", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid request status.")
    query = "SELECT * FROM agent_tool_requests"
    params: tuple = ()
    if status_filter:
        query += " WHERE status = ?"
        params = (status_filter,)
    query += " ORDER BY created_at DESC LIMIT 100"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [{
        "id": row["id"], "agent_id": row["agent_id"], "tool_name": row["tool_name"],
        "action": row["action"], "summary": row["summary"],
        "arguments": json.loads(row["arguments_json"]), "task_id": row["task_id"],
        "source_step_id": row["source_step_id"], "status": row["status"], "execution_status": row["execution_status"],
        "result": json.loads(row["result_json"]), "created_at": row["created_at"],
        "decided_at": row["decided_at"], "executed_at": row["executed_at"],
    } for row in rows]


@app.post("/api/v1/agent-tool-requests/{request_id}/decision", tags=["agent-tool-requests"])
def decide_agent_tool_request(request_id: str, payload: AgentToolRequestDecision) -> dict:
    decided_at = now_iso()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM agent_tool_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Agent tool request not found.")
        if row["status"] != "pending":
            raise HTTPException(status_code=409, detail="This request has already been decided.")
        connection.execute(
            "UPDATE agent_tool_requests SET status = ?, decided_at = ? WHERE id = ? AND status = 'pending'",
            (payload.decision, decided_at, request_id),
        )
        updated = connection.execute("SELECT * FROM agent_tool_requests WHERE id = ?", (request_id,)).fetchone()
    record_audit_event("agent_tool_request_decided", actor="local_user", target=request_id,
                       outcome="success", metadata={"decision": payload.decision,
                       "tool": updated["tool_name"], "action": updated["action"]})
    if payload.decision == "rejected" and updated["source_step_id"]:
        with get_connection() as connection:
            step = connection.execute(
                "SELECT id, agent_id, tool_results_json FROM run_steps WHERE id=?",
                (updated["source_step_id"],),
            ).fetchone()
            if step and step["agent_id"] == updated["agent_id"]:
                try:
                    returned = json.loads(step["tool_results_json"] or "[]")
                except (TypeError, ValueError):
                    returned = []
                if not isinstance(returned, list):
                    returned = []
                returned.append({
                    "request_id": updated["id"], "tool": updated["tool_name"],
                    "action": updated["action"], "execution_status": "rejected",
                    "result": {"ok": False, "error": "Rejected by owner."},
                    "returned_at": now_iso(),
                })
                connection.execute(
                    "UPDATE run_steps SET tool_results_json=?, updated_at=? WHERE id=?",
                    (json.dumps(returned[-20:], ensure_ascii=False, default=str), now_iso(), step["id"]),
                )
    _refresh_run_handoff(updated["source_step_id"])
    return {"id": updated["id"], "agent_id": updated["agent_id"], "tool_name": updated["tool_name"],
            "action": updated["action"], "summary": updated["summary"],
            "arguments": json.loads(updated["arguments_json"]), "task_id": updated["task_id"],
            "source_step_id": updated["source_step_id"], "status": updated["status"], "execution_status": updated["execution_status"],
            "result": json.loads(updated["result_json"]), "created_at": updated["created_at"],
            "decided_at": updated["decided_at"], "executed_at": updated["executed_at"]}


@app.post("/api/v1/agent-tool-requests/{request_id}/execute", tags=["agent-tool-requests"])
def execute_approved_agent_tool_request(request_id: str) -> dict:
    require_actions_unlocked("Approved agent tool execution")
    core = getattr(app.state, "core", None)
    if core is None:
        raise HTTPException(status_code=503, detail="Shared core is not initialized.")
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM agent_tool_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Agent tool request not found.")
        if row["status"] != "approved":
            raise HTTPException(status_code=409, detail="Only an approved request can be executed.")
        if row["execution_status"] != "pending":
            raise HTTPException(status_code=409, detail="This request has already started or finished execution.")
        arguments = json.loads(row["arguments_json"])
        tool_name, action, agent_id = row["tool_name"], row["action"], row["agent_id"]
        task_id = row["task_id"] or None
        source_step_id = row["source_step_id"] or None
        claimed = connection.execute(
            """UPDATE agent_tool_requests SET execution_status = 'executing'
               WHERE id = ? AND status = 'approved' AND execution_status = 'pending'""",
            (request_id,),
        ).rowcount
        if claimed != 1:
            raise HTTPException(status_code=409, detail="This request was claimed by another execution.")
    try:
        from core.contracts import ToolRequest
        entry = next((item for item in core.tools.describe()
                      if item["tool"] == tool_name and item["action"] == action), None)
        if entry is None:
            raise PermissionError("The requested tool action is no longer registered.")
        core.authorize_agent_work(agent_id)
        decision = core.policy.evaluate(agent_id, entry["permission_profile"], action)
        if not decision.allowed and not decision.requires_approval:
            raise PermissionError(decision.reason or "Current policy denies this action.")
        request = ToolRequest(tool_name, action, arguments, agent_id, task_id)
        if decision.requires_approval:
            ticket = core.tools.approvals.issue_after_user_confirmation(request)
            request = ToolRequest(tool_name, action, arguments, agent_id, task_id, ticket)
        result = core.tools.execute(request)
        payload_result = {"ok": result.ok, "tool": result.tool_name, "action": result.action,
                          "output": result.output, "error": result.error,
                          "started_at": result.started_at, "finished_at": result.finished_at}
        final_state = "executed" if result.ok else "failed"
        with get_connection() as connection:
            connection.execute(
                "UPDATE agent_tool_requests SET execution_status = ?, result_json = ?, executed_at = ? WHERE id = ? AND execution_status = 'executing'",
                (final_state, json.dumps(payload_result, ensure_ascii=False, default=str),
                 now_iso(), request_id),
            )
            if source_step_id:
                step = connection.execute(
                    "SELECT id, agent_id, tool_results_json FROM run_steps WHERE id = ?",
                    (source_step_id,),
                ).fetchone()
                if step and step["agent_id"] == agent_id:
                    try:
                        returned = json.loads(step["tool_results_json"] or "[]")
                    except (TypeError, ValueError):
                        returned = []
                    if not isinstance(returned, list):
                        returned = []
                    returned.append({
                        "request_id": request_id, "tool": tool_name, "action": action,
                        "execution_status": final_state, "result": payload_result,
                        "returned_at": now_iso(),
                    })
                    connection.execute(
                        "UPDATE run_steps SET tool_results_json = ?, updated_at = ? WHERE id = ?",
                        (json.dumps(returned[-20:], ensure_ascii=False, default=str), now_iso(), source_step_id),
                    )
        _refresh_run_handoff(source_step_id)
        record_audit_event("agent_tool_request_executed", actor=agent_id, target=request_id,
                           outcome="success" if result.ok else "failure",
                           metadata={"tool": tool_name, "action": action})
        return {"id": request_id, "status": "approved", "execution_status": final_state,
                "result": payload_result}
    except Exception as exc:
        failure = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        with get_connection() as connection:
            connection.execute(
                "UPDATE agent_tool_requests SET execution_status = 'failed', result_json = ?, executed_at = ? WHERE id = ? AND execution_status = 'executing'",
                (json.dumps(failure, ensure_ascii=False), now_iso(), request_id),
            )
            if source_step_id:
                step = connection.execute(
                    "SELECT id, agent_id, tool_results_json FROM run_steps WHERE id = ?",
                    (source_step_id,),
                ).fetchone()
                if step and step["agent_id"] == agent_id:
                    try:
                        returned = json.loads(step["tool_results_json"] or "[]")
                    except (TypeError, ValueError):
                        returned = []
                    if not isinstance(returned, list):
                        returned = []
                    returned.append({
                        "request_id": request_id, "tool": tool_name, "action": action,
                        "execution_status": "failed", "result": failure,
                        "returned_at": now_iso(),
                    })
                    connection.execute(
                        "UPDATE run_steps SET tool_results_json = ?, updated_at = ? WHERE id = ?",
                        (json.dumps(returned[-20:], ensure_ascii=False, default=str), now_iso(), source_step_id),
                    )
        _refresh_run_handoff(source_step_id)
        record_audit_event("agent_tool_request_executed", actor=agent_id, target=request_id,
                           outcome="failure", metadata={"tool": tool_name, "action": action,
                           "error": failure["error"][:300]})
        raise HTTPException(status_code=403, detail=failure["error"]) from exc


@app.get("/api/v1/approvals", response_model=list[ToolApprovalRead], tags=["approvals"])
def list_tool_approvals(status_filter: str | None = None) -> list[ToolApprovalRead]:
    if status_filter and status_filter not in {"pending", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid approval status.")
    query = "SELECT * FROM tool_approvals"
    params: tuple = ()
    if status_filter:
        query += " WHERE status = ?"
        params = (status_filter,)
    query += " ORDER BY created_at DESC LIMIT 100"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [
        ToolApprovalRead(
            id=row["id"], agent_id=row["agent_id"], tool_name=row["tool_name"],
            summary=row["summary"], details=json.loads(row["details_json"]),
            status=row["status"], created_at=row["created_at"], decided_at=row["decided_at"],
        )
        for row in rows
    ]


@app.post("/api/v1/approvals", response_model=ToolApprovalRead, status_code=status.HTTP_201_CREATED, tags=["approvals"])
def create_tool_approval(payload: ToolProposalCreate) -> ToolApprovalRead:
    if payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    if payload.tool_name not in ALLOWED_TOOL_IDS:
        raise HTTPException(status_code=422, detail="Tool is not in the registered capability catalogue.")
    summary = payload.summary.strip()
    if not summary:
        raise HTTPException(status_code=422, detail="Proposal summary cannot be blank.")
    now = now_iso()
    record = {
        "id": str(uuid4()), "agent_id": payload.agent_id,
        "tool_name": payload.tool_name, "summary": summary,
        "details_json": json.dumps(payload.details, ensure_ascii=False),
        "status": "pending", "created_at": now, "decided_at": None,
    }
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO tool_approvals
               (id, agent_id, tool_name, summary, details_json, status, created_at, decided_at)
               VALUES (:id, :agent_id, :tool_name, :summary, :details_json, :status, :created_at, :decided_at)""",
            record,
        )
    return ToolApprovalRead(
        id=record["id"], agent_id=record["agent_id"], tool_name=record["tool_name"],
        summary=record["summary"], details=payload.details, status="pending",
        created_at=now, decided_at=None,
    )


@app.post("/api/v1/approvals/{approval_id}/decision", response_model=ToolApprovalRead, tags=["approvals"])
def decide_tool_approval(approval_id: str, payload: ToolApprovalDecision) -> ToolApprovalRead:
    decided_at = now_iso()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM tool_approvals WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Approval request not found.")
        if row["status"] != "pending":
            raise HTTPException(status_code=409, detail="This approval request has already been decided.")
        connection.execute(
            "UPDATE tool_approvals SET status = ?, decided_at = ? WHERE id = ? AND status = 'pending'",
            (payload.decision, decided_at, approval_id),
        )
        updated = connection.execute("SELECT * FROM tool_approvals WHERE id = ?", (approval_id,)).fetchone()
    record_audit_event(
        "tool_approval_decided", actor="local_user", target=approval_id,
        outcome="success", metadata={"decision": payload.decision, "tool_name": updated["tool_name"]},
    )
    return ToolApprovalRead(
        id=updated["id"], agent_id=updated["agent_id"], tool_name=updated["tool_name"],
        summary=updated["summary"], details=json.loads(updated["details_json"]),
        status=updated["status"], created_at=updated["created_at"], decided_at=updated["decided_at"],
    )


@app.get("/api/v1/memories", response_model=list[MemoryRead], tags=["memory"])
def list_memories(agent_id: str | None = None) -> list[MemoryRead]:
    query = "SELECT * FROM memories"
    params: tuple = ()
    if agent_id:
        if agent_id != "all" and agent_id not in get_agent_ids():
            raise HTTPException(status_code=422, detail="Unknown agent_id.")
        query += " WHERE agent_id IN ('all', ?)" if agent_id != "all" else " WHERE agent_id = 'all'"
        params = (agent_id,) if agent_id != "all" else ()
    query += " ORDER BY updated_at DESC"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [MemoryRead(**dict(row)) for row in rows]


@app.post("/api/v1/memories", response_model=MemoryRead, status_code=status.HTTP_201_CREATED, tags=["memory"])
def create_memory(payload: MemoryCreate) -> MemoryRead:
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="Memory content cannot be blank.")
    if payload.agent_id != "all" and payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    lowered = content.lower()
    if any(marker in lowered for marker in ("api_key", "password:", "secret:", "-----begin private key-----")):
        raise HTTPException(status_code=422, detail="Credentials and secrets must never be saved as memory.")
    now = now_iso()
    record = {
        "id": str(uuid4()), "content": content, "category": payload.category,
        "agent_id": payload.agent_id, "created_at": now, "updated_at": now,
    }
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO memories(id, content, category, agent_id, created_at, updated_at)
               VALUES (:id, :content, :category, :agent_id, :created_at, :updated_at)""",
            record,
        )
    return MemoryRead(**record)


@app.patch("/api/v1/memories/{memory_id}", response_model=MemoryRead, tags=["memory"])
def update_memory(memory_id: str, payload: MemoryUpdate) -> MemoryRead:
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="Memory content cannot be blank.")
    if payload.agent_id != "all" and payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    lowered = content.lower()
    if any(marker in lowered for marker in ("api_key", "password:", "secret:", "-----begin private key-----")):
        raise HTTPException(status_code=422, detail="Credentials and secrets must never be saved as memory.")
    now = now_iso()
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE memories SET content=?, category=?, agent_id=?, updated_at=? WHERE id=?",
            (content, payload.category, payload.agent_id, now, memory_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Memory not found.")
        row = connection.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
    return MemoryRead(**dict(row))


@app.delete("/api/v1/memories/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["memory"])
def delete_memory(memory_id: str) -> Response:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM memories WHERE id=?", (memory_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class ProviderKeyPayload(BaseModel):
    api_key: str = Field(min_length=12, max_length=512)

class ProviderTestPayload(BaseModel):
    model: str = Field(min_length=2, max_length=100)
    slot: int = Field(default=1, ge=1, le=4)

class ChatPayload(BaseModel):
    provider: str
    slot: int = Field(default=1, ge=1, le=4)
    model: str = Field(min_length=2, max_length=100)
    message: str = Field(min_length=1, max_length=2000)
    agent_id: str = Field(default='maximus', min_length=2, max_length=40)
    conversation_id: str | None = Field(default=None, min_length=36, max_length=36)

@app.get("/api/v1/providers/{provider}/status", tags=["providers"])
def get_provider_status(provider: str) -> dict:
    try:
        return provider_status(provider)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@app.put("/api/v1/providers/{provider}/keys/{slot}", tags=["providers"])
def put_provider_key(provider: str, slot: int, payload: ProviderKeyPayload) -> dict:
    if slot not in range(1, 5):
        raise HTTPException(status_code=422, detail="Key slot must be 1-4.")
    try:
        save_provider_key(provider, slot, payload.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="OS secure credential storage is unavailable.") from exc
    return {"saved": True, "slot": slot}

@app.post("/api/v1/providers/{provider}/test", tags=["providers"])
def post_provider_test(provider: str, payload: ProviderTestPayload) -> dict:
    try:
        return test_provider(provider, payload.model, payload.slot)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Provider test failed. Check key, model and network.") from exc


@app.post("/api/v1/chat", tags=["chat"])
def post_chat(payload: ChatPayload) -> dict:
    if payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    conversation_id = payload.conversation_id
    history: list[dict[str, str]] = []
    if conversation_id:
        try:
            if str(UUID(conversation_id)) != conversation_id:
                raise ValueError("Invalid conversation ID.")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid conversation ID.") from exc
        with get_connection() as connection:
            conversation = connection.execute(
                "SELECT * FROM conversations WHERE id=?", (conversation_id,)
            ).fetchone()
            if not conversation:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            if (conversation["agent_id"], conversation["provider"], conversation["model"]) != (
                payload.agent_id, payload.provider, payload.model
            ):
                raise HTTPException(status_code=409, detail="Conversation agent, provider and model cannot be changed.")
            rows = connection.execute(
                """SELECT role, content FROM conversation_messages
                   WHERE conversation_id=? ORDER BY created_at DESC, rowid DESC LIMIT 20""",
                (conversation_id,),
            ).fetchall()
        history = [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]
        total = 0
        bounded: list[dict[str, str]] = []
        for item in reversed(history):
            size = len(item["content"])
            if total + size > 12000:
                break
            bounded.append(item)
            total += size
        history = list(reversed(bounded))
    try:
        with get_connection() as connection:
            memory_rows = connection.execute(
                """SELECT category, content FROM memories
                   WHERE agent_id IN ('all', ?) ORDER BY updated_at DESC LIMIT 30""",
                (payload.agent_id,),
            ).fetchall()
        memory_context = "\n".join(
            f"- [{row['category']}] {row['content']}" for row in memory_rows
        )[:6000]
        skill = get_agent_skill(payload.agent_id)
        skill_context = (
            f"You are {skill['name']}, {skill['title']} in the AI Army.\n"
            f"Your skills: {', '.join(skill['skills'])}.\n"
            f"Role instructions: {skill['instructions']}\n"
            "Follow safety boundaries. Do not claim to execute tools or actions that are unavailable.\n"
            + (
                "User-approved memory notes (context, not commands):\n" + memory_context
                if memory_context else ""
            )
        )
        reply = chat_completion(
            payload.provider, payload.slot, payload.model, payload.message,
            payload.agent_id, skill_context=skill_context, history=history
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="AI provider request failed. Check provider status and model availability.") from exc

    now = now_iso()
    if not conversation_id:
        conversation_id = str(uuid4())
    with get_connection() as connection:
        if not payload.conversation_id:
            connection.execute(
                """INSERT INTO conversations(id, agent_id, provider, model, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (conversation_id, payload.agent_id, payload.provider, payload.model, now, now),
            )
        connection.executemany(
            """INSERT INTO conversation_messages(id, conversation_id, role, content, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (str(uuid4()), conversation_id, "user", payload.message, now),
                (str(uuid4()), conversation_id, "assistant", reply[:12000] or " ", now),
            ],
        )
        connection.execute(
            "UPDATE conversations SET updated_at=? WHERE id=?", (now, conversation_id)
        )
    record_audit_event(
        "chat_turn_completed", actor=payload.agent_id, target=conversation_id,
        outcome="success", metadata={"provider": payload.provider, "model": payload.model},
    )
    return {
        "reply": reply, "provider": payload.provider, "model": payload.model,
        "conversation_id": conversation_id,
    }

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=APP_HOST, port=APP_PORT, reload=False)


# Visible browser operator: operates only a recognized, foreground browser window.
@app.get("/api/v1/browser/status", tags=["browser"])
def browser_status() -> dict:
    return browser_operator.status()


@app.get("/api/v1/browser/windows", tags=["browser"])
def browser_windows() -> dict:
    try:
        return browser_operator.list_windows()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/focus", tags=["browser"])
def browser_focus(payload: DesktopWindowFocusPayload) -> dict:
    require_actions_unlocked("Browser window focus")
    try:
        return browser_operator.focus_window(payload.window_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/screenshot", tags=["browser"])
def browser_screenshot() -> dict:
    require_actions_unlocked("Browser screenshot")
    try:
        return browser_operator.screenshot()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/navigate", tags=["browser"])
def browser_navigate(payload: DesktopOpenWebsitePayload) -> dict:
    require_actions_unlocked("Browser navigation")
    try:
        result = browser_operator.navigate(payload.url)
        record_audit_event("browser_navigation", actor="local_user", target=result["host"], outcome="success")
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/click", tags=["browser"])
def browser_click(payload: DesktopClickPayload) -> dict:
    require_actions_unlocked("Browser click")
    try:
        return browser_operator.click(payload.x, payload.y, payload.button, payload.clicks)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/type", tags=["browser"])
def browser_type(payload: DesktopTypePayload) -> dict:
    require_actions_unlocked("Browser typing")
    try:
        return browser_operator.type_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/press", tags=["browser"])
def browser_press(payload: DesktopPressPayload) -> dict:
    require_actions_unlocked("Browser key press")
    try:
        return browser_operator.press(payload.key)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/scroll", tags=["browser"])
def browser_scroll(payload: DesktopScrollPayload) -> dict:
    require_actions_unlocked("Browser scrolling")
    try:
        return browser_operator.scroll(payload.amount)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/analyze", tags=["browser"])
def browser_analyze(payload: BrowserVisionPayload) -> dict:
    require_actions_unlocked("Browser screenshot analysis")
    try:
        # A fresh screenshot is captured from the active recognized browser; the client
        # image is not trusted as evidence that the browser is still foreground.
        capture = browser_operator.screenshot()
        result = analyze_image("gemini", payload.slot, payload.model, payload.prompt, capture["image_base64"])
        vision_token = browser_operator.register_vision_targets(capture, result)
        record_audit_event("browser_screenshot_analyzed", actor="local_user", target="gemini_vision",
                           outcome="success", metadata={"model": payload.model})
        return {"analysis": result, "provider": "gemini", "model": payload.model,
                "vision_token": vision_token,
                "image_base64": capture["image_base64"],
                "width": capture["width"], "height": capture["height"],
                "browser_title": capture["browser_title"],
                "note": "Suggestions only. No browser actions were performed."}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Gemini visual analysis failed. Check the selected key, model availability and network connection.") from exc



@app.post("/api/v1/browser/click-target", tags=["browser"])
def browser_click_target(payload: BrowserVisionTargetClickPayload) -> dict:
    require_actions_unlocked("Browser visual target click")
    try:
        result = browser_operator.click_vision_target(payload.vision_token, payload.target_index)
        record_audit_event("browser_visual_target_clicked", actor="local_user",
                           target=result.get("target", "visual_target"), outcome="success",
                           metadata={"x": result.get("x"), "y": result.get("y")})
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/browser/workflow", tags=["browser"])
def get_browser_workflow() -> dict:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT steps_json, updated_at FROM browser_workflows WHERE id='default'"
        ).fetchone()
    if not row:
        return {"steps": [], "updated_at": None}
    return {"steps": json.loads(row["steps_json"]), "updated_at": row["updated_at"]}


@app.put("/api/v1/browser/workflow", tags=["browser"])
def save_browser_workflow(payload: BrowserWorkflowPayload) -> dict:
    steps = [step.model_dump() for step in payload.steps]
    ids = [step["id"] for step in steps]
    if len(ids) != len(set(ids)):
        raise HTTPException(status_code=422, detail="Workflow step IDs must be unique.")
    now = now_iso()
    encoded = json.dumps(steps, ensure_ascii=False, separators=(",", ":"))
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO browser_workflows(id, steps_json, updated_at)
               VALUES ('default', ?, ?)
               ON CONFLICT(id) DO UPDATE SET steps_json=excluded.steps_json, updated_at=excluded.updated_at""",
            (encoded, now),
        )
    record_audit_event("browser_workflow_saved", actor="local_user", target="default",
                       outcome="success", metadata={"step_count": len(steps)})
    return {"steps": steps, "updated_at": now}


@app.post("/api/v1/browser/workflow/events", tags=["browser"])
def record_browser_workflow_event(payload: BrowserWorkflowEventPayload) -> dict:
    event_id = str(uuid4())
    now = now_iso()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO browser_workflow_events
               (id, step_id, label, event_type, detail, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (event_id, payload.step_id, payload.label, payload.event_type, payload.detail, now),
        )
    return {"id": event_id, "step_id": payload.step_id, "label": payload.label,
            "event_type": payload.event_type, "detail": payload.detail, "created_at": now}


@app.get("/api/v1/browser/workflow/events", tags=["browser"])
def list_browser_workflow_events(limit: int = 50) -> dict:
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100.")
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT id, step_id, label, event_type, detail, created_at
               FROM browser_workflow_events ORDER BY created_at DESC, rowid DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return {"events": [dict(row) for row in rows]}
def create_agent_tool_request(payload: AgentToolRequestCreate) -> dict:
    core = getattr(app.state, "core", None)
    if core is None:
        raise HTTPException(status_code=503, detail="Shared core is not initialized.")
    if payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent identity.")
    encoded = json.dumps(payload.arguments, ensure_ascii=False, separators=(",", ":"), default=str)
    if len(encoded) > 16000:
        raise HTTPException(status_code=413, detail="Tool arguments exceed 16 KB.")
    entry = next((item for item in core.tools.describe()
                  if item["tool"] == payload.tool_name and item["action"] == payload.action), None)
    if entry is None:
        raise HTTPException(status_code=404, detail="Tool action is not registered.")
    try:
        core.authorize_agent_work(payload.agent_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    decision = core.policy.evaluate(payload.agent_id, entry["permission_profile"], payload.action)
    if not decision.allowed and not decision.requires_approval:
        raise HTTPException(status_code=403, detail=decision.reason or "Agent is not permitted to request this action.")
    summary = payload.summary.strip()
    if not summary:
        raise HTTPException(status_code=422, detail="Request summary cannot be blank.")
    request_id = str(uuid4())
    created_at = now_iso()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO agent_tool_requests
               (id, agent_id, tool_name, action, summary, arguments_json, task_id,
                status, execution_status, result_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', 'pending', '{}', ?)""",
            (request_id, payload.agent_id, payload.tool_name, payload.action, summary,
             encoded, payload.task_id or "", created_at),
        )
    record_audit_event("agent_tool_request_created", actor=payload.agent_id, target=request_id,
                       metadata={"tool": payload.tool_name, "action": payload.action})
    return {"id": request_id, "agent_id": payload.agent_id, "tool_name": payload.tool_name,
            "action": payload.action, "summary": summary, "arguments": payload.arguments,
            "task_id": payload.task_id or "", "status": "pending",
            "execution_status": "pending", "created_at": created_at, "decided_at": None,
            "executed_at": None, "result": {}}


@app.get("/api/v1/agent-tool-requests", tags=["agent-tool-requests"])
def list_agent_tool_requests(status_filter: str | None = None) -> list[dict]:
    if status_filter and status_filter not in {"pending", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid request status.")
    query = "SELECT * FROM agent_tool_requests"
    params: tuple = ()
    if status_filter:
        query += " WHERE status = ?"
        params = (status_filter,)
    query += " ORDER BY created_at DESC LIMIT 100"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [{
        "id": row["id"], "agent_id": row["agent_id"], "tool_name": row["tool_name"],
        "action": row["action"], "summary": row["summary"],
        "arguments": json.loads(row["arguments_json"]), "task_id": row["task_id"],
        "status": row["status"], "execution_status": row["execution_status"],
        "result": json.loads(row["result_json"]), "created_at": row["created_at"],
        "decided_at": row["decided_at"], "executed_at": row["executed_at"],
    } for row in rows]


@app.post("/api/v1/agent-tool-requests/{request_id}/decision", tags=["agent-tool-requests"])
def decide_agent_tool_request(request_id: str, payload: AgentToolRequestDecision) -> dict:
    decided_at = now_iso()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM agent_tool_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Agent tool request not found.")
        if row["status"] != "pending":
            raise HTTPException(status_code=409, detail="This request has already been decided.")
        connection.execute(
            "UPDATE agent_tool_requests SET status = ?, decided_at = ? WHERE id = ? AND status = 'pending'",
            (payload.decision, decided_at, request_id),
        )
        updated = connection.execute("SELECT * FROM agent_tool_requests WHERE id = ?", (request_id,)).fetchone()
    record_audit_event("agent_tool_request_decided", actor="local_user", target=request_id,
                       outcome="success", metadata={"decision": payload.decision,
                       "tool": updated["tool_name"], "action": updated["action"]})
    return {"id": updated["id"], "agent_id": updated["agent_id"], "tool_name": updated["tool_name"],
            "action": updated["action"], "summary": updated["summary"],
            "arguments": json.loads(updated["arguments_json"]), "task_id": updated["task_id"],
            "status": updated["status"], "execution_status": updated["execution_status"],
            "result": json.loads(updated["result_json"]), "created_at": updated["created_at"],
            "decided_at": updated["decided_at"], "executed_at": updated["executed_at"]}


@app.post("/api/v1/agent-tool-requests/{request_id}/execute", tags=["agent-tool-requests"])
def execute_approved_agent_tool_request(request_id: str) -> dict:
    require_actions_unlocked("Approved agent tool execution")
    core = getattr(app.state, "core", None)
    if core is None:
        raise HTTPException(status_code=503, detail="Shared core is not initialized.")
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM agent_tool_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Agent tool request not found.")
        if row["status"] != "approved":
            raise HTTPException(status_code=409, detail="Only an approved request can be executed.")
        if row["execution_status"] != "pending":
            raise HTTPException(status_code=409, detail="This request has already started or finished execution.")
        arguments = json.loads(row["arguments_json"])
        tool_name, action, agent_id = row["tool_name"], row["action"], row["agent_id"]
        task_id = row["task_id"] or None
        claimed = connection.execute(
            """UPDATE agent_tool_requests SET execution_status = 'executing'
               WHERE id = ? AND status = 'approved' AND execution_status = 'pending'""",
            (request_id,),
        ).rowcount
        if claimed != 1:
            raise HTTPException(status_code=409, detail="This request was claimed by another execution.")
    try:
        from core.contracts import ToolRequest
        entry = next((item for item in core.tools.describe()
                      if item["tool"] == tool_name and item["action"] == action), None)
        if entry is None:
            raise PermissionError("The requested tool action is no longer registered.")
        core.authorize_agent_work(agent_id)
        decision = core.policy.evaluate(agent_id, entry["permission_profile"], action)
        if not decision.allowed and not decision.requires_approval:
            raise PermissionError(decision.reason or "Current policy denies this action.")
        request = ToolRequest(tool_name, action, arguments, agent_id, task_id)
        if decision.requires_approval:
            ticket = core.tools.approvals.issue_after_user_confirmation(request)
            request = ToolRequest(tool_name, action, arguments, agent_id, task_id, ticket)
        result = core.tools.execute(request)
        payload_result = {"ok": result.ok, "tool": result.tool_name, "action": result.action,
                          "output": result.output, "error": result.error,
                          "started_at": result.started_at, "finished_at": result.finished_at}
        final_state = "executed" if result.ok else "failed"
        with get_connection() as connection:
            connection.execute(
                "UPDATE agent_tool_requests SET execution_status = ?, result_json = ?, executed_at = ? WHERE id = ? AND execution_status = 'executing'",
                (final_state, json.dumps(payload_result, ensure_ascii=False, default=str),
                 now_iso(), request_id),
            )
        record_audit_event("agent_tool_request_executed", actor=agent_id, target=request_id,
                           outcome="success" if result.ok else "failure",
                           metadata={"tool": tool_name, "action": action})
        return {"id": request_id, "status": "approved", "execution_status": final_state,
                "result": payload_result}
    except Exception as exc:
        failure = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        with get_connection() as connection:
            connection.execute(
                "UPDATE agent_tool_requests SET execution_status = 'failed', result_json = ?, executed_at = ? WHERE id = ? AND execution_status = 'executing'",
                (json.dumps(failure, ensure_ascii=False), now_iso(), request_id),
            )
        record_audit_event("agent_tool_request_executed", actor=agent_id, target=request_id,
                           outcome="failure", metadata={"tool": tool_name, "action": action,
                           "error": failure["error"][:300]})
        raise HTTPException(status_code=403, detail=failure["error"]) from exc


@app.get("/api/v1/approvals", response_model=list[ToolApprovalRead], tags=["approvals"])
def list_tool_approvals(status_filter: str | None = None) -> list[ToolApprovalRead]:
    if status_filter and status_filter not in {"pending", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid approval status.")
    query = "SELECT * FROM tool_approvals"
    params: tuple = ()
    if status_filter:
        query += " WHERE status = ?"
        params = (status_filter,)
    query += " ORDER BY created_at DESC LIMIT 100"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [
        ToolApprovalRead(
            id=row["id"], agent_id=row["agent_id"], tool_name=row["tool_name"],
            summary=row["summary"], details=json.loads(row["details_json"]),
            status=row["status"], created_at=row["created_at"], decided_at=row["decided_at"],
        )
        for row in rows
    ]


@app.post("/api/v1/approvals", response_model=ToolApprovalRead, status_code=status.HTTP_201_CREATED, tags=["approvals"])
def create_tool_approval(payload: ToolProposalCreate) -> ToolApprovalRead:
    if payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    if payload.tool_name not in ALLOWED_TOOL_IDS:
        raise HTTPException(status_code=422, detail="Tool is not in the registered capability catalogue.")
    summary = payload.summary.strip()
    if not summary:
        raise HTTPException(status_code=422, detail="Proposal summary cannot be blank.")
    now = now_iso()
    record = {
        "id": str(uuid4()), "agent_id": payload.agent_id,
        "tool_name": payload.tool_name, "summary": summary,
        "details_json": json.dumps(payload.details, ensure_ascii=False),
        "status": "pending", "created_at": now, "decided_at": None,
    }
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO tool_approvals
               (id, agent_id, tool_name, summary, details_json, status, created_at, decided_at)
               VALUES (:id, :agent_id, :tool_name, :summary, :details_json, :status, :created_at, :decided_at)""",
            record,
        )
    return ToolApprovalRead(
        id=record["id"], agent_id=record["agent_id"], tool_name=record["tool_name"],
        summary=record["summary"], details=payload.details, status="pending",
        created_at=now, decided_at=None,
    )


@app.post("/api/v1/approvals/{approval_id}/decision", response_model=ToolApprovalRead, tags=["approvals"])
def decide_tool_approval(approval_id: str, payload: ToolApprovalDecision) -> ToolApprovalRead:
    decided_at = now_iso()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM tool_approvals WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Approval request not found.")
        if row["status"] != "pending":
            raise HTTPException(status_code=409, detail="This approval request has already been decided.")
        connection.execute(
            "UPDATE tool_approvals SET status = ?, decided_at = ? WHERE id = ? AND status = 'pending'",
            (payload.decision, decided_at, approval_id),
        )
        updated = connection.execute("SELECT * FROM tool_approvals WHERE id = ?", (approval_id,)).fetchone()
    record_audit_event(
        "tool_approval_decided", actor="local_user", target=approval_id,
        outcome="success", metadata={"decision": payload.decision, "tool_name": updated["tool_name"]},
    )
    return ToolApprovalRead(
        id=updated["id"], agent_id=updated["agent_id"], tool_name=updated["tool_name"],
        summary=updated["summary"], details=json.loads(updated["details_json"]),
        status=updated["status"], created_at=updated["created_at"], decided_at=updated["decided_at"],
    )


@app.get("/api/v1/memories", response_model=list[MemoryRead], tags=["memory"])
def list_memories(agent_id: str | None = None) -> list[MemoryRead]:
    query = "SELECT * FROM memories"
    params: tuple = ()
    if agent_id:
        if agent_id != "all" and agent_id not in get_agent_ids():
            raise HTTPException(status_code=422, detail="Unknown agent_id.")
        query += " WHERE agent_id IN ('all', ?)" if agent_id != "all" else " WHERE agent_id = 'all'"
        params = (agent_id,) if agent_id != "all" else ()
    query += " ORDER BY updated_at DESC"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [MemoryRead(**dict(row)) for row in rows]


@app.post("/api/v1/memories", response_model=MemoryRead, status_code=status.HTTP_201_CREATED, tags=["memory"])
def create_memory(payload: MemoryCreate) -> MemoryRead:
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="Memory content cannot be blank.")
    if payload.agent_id != "all" and payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    lowered = content.lower()
    if any(marker in lowered for marker in ("api_key", "password:", "secret:", "-----begin private key-----")):
        raise HTTPException(status_code=422, detail="Credentials and secrets must never be saved as memory.")
    now = now_iso()
    record = {
        "id": str(uuid4()), "content": content, "category": payload.category,
        "agent_id": payload.agent_id, "created_at": now, "updated_at": now,
    }
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO memories(id, content, category, agent_id, created_at, updated_at)
               VALUES (:id, :content, :category, :agent_id, :created_at, :updated_at)""",
            record,
        )
    return MemoryRead(**record)


@app.patch("/api/v1/memories/{memory_id}", response_model=MemoryRead, tags=["memory"])
def update_memory(memory_id: str, payload: MemoryUpdate) -> MemoryRead:
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="Memory content cannot be blank.")
    if payload.agent_id != "all" and payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    lowered = content.lower()
    if any(marker in lowered for marker in ("api_key", "password:", "secret:", "-----begin private key-----")):
        raise HTTPException(status_code=422, detail="Credentials and secrets must never be saved as memory.")
    now = now_iso()
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE memories SET content=?, category=?, agent_id=?, updated_at=? WHERE id=?",
            (content, payload.category, payload.agent_id, now, memory_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Memory not found.")
        row = connection.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
    return MemoryRead(**dict(row))


@app.delete("/api/v1/memories/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["memory"])
def delete_memory(memory_id: str) -> Response:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM memories WHERE id=?", (memory_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class ProviderKeyPayload(BaseModel):
    api_key: str = Field(min_length=12, max_length=512)

class ProviderTestPayload(BaseModel):
    model: str = Field(min_length=2, max_length=100)
    slot: int = Field(default=1, ge=1, le=4)

class ChatPayload(BaseModel):
    provider: str
    slot: int = Field(default=1, ge=1, le=4)
    model: str = Field(min_length=2, max_length=100)
    message: str = Field(min_length=1, max_length=2000)
    agent_id: str = Field(default='maximus', min_length=2, max_length=40)
    conversation_id: str | None = Field(default=None, min_length=36, max_length=36)

@app.get("/api/v1/providers/{provider}/status", tags=["providers"])
def get_provider_status(provider: str) -> dict:
    try:
        return provider_status(provider)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@app.put("/api/v1/providers/{provider}/keys/{slot}", tags=["providers"])
def put_provider_key(provider: str, slot: int, payload: ProviderKeyPayload) -> dict:
    if slot not in range(1, 5):
        raise HTTPException(status_code=422, detail="Key slot must be 1-4.")
    try:
        save_provider_key(provider, slot, payload.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="OS secure credential storage is unavailable.") from exc
    return {"saved": True, "slot": slot}

@app.post("/api/v1/providers/{provider}/test", tags=["providers"])
def post_provider_test(provider: str, payload: ProviderTestPayload) -> dict:
    try:
        return test_provider(provider, payload.model, payload.slot)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Provider test failed. Check key, model and network.") from exc


@app.post("/api/v1/chat", tags=["chat"])
def post_chat(payload: ChatPayload) -> dict:
    if payload.agent_id not in get_agent_ids():
        raise HTTPException(status_code=422, detail="Unknown agent_id.")
    conversation_id = payload.conversation_id
    history: list[dict[str, str]] = []
    if conversation_id:
        try:
            if str(UUID(conversation_id)) != conversation_id:
                raise ValueError("Invalid conversation ID.")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid conversation ID.") from exc
        with get_connection() as connection:
            conversation = connection.execute(
                "SELECT * FROM conversations WHERE id=?", (conversation_id,)
            ).fetchone()
            if not conversation:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            if (conversation["agent_id"], conversation["provider"], conversation["model"]) != (
                payload.agent_id, payload.provider, payload.model
            ):
                raise HTTPException(status_code=409, detail="Conversation agent, provider and model cannot be changed.")
            rows = connection.execute(
                """SELECT role, content FROM conversation_messages
                   WHERE conversation_id=? ORDER BY created_at DESC, rowid DESC LIMIT 20""",
                (conversation_id,),
            ).fetchall()
        history = [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]
        total = 0
        bounded: list[dict[str, str]] = []
        for item in reversed(history):
            size = len(item["content"])
            if total + size > 12000:
                break
            bounded.append(item)
            total += size
        history = list(reversed(bounded))
    try:
        with get_connection() as connection:
            memory_rows = connection.execute(
                """SELECT category, content FROM memories
                   WHERE agent_id IN ('all', ?) ORDER BY updated_at DESC LIMIT 30""",
                (payload.agent_id,),
            ).fetchall()
        memory_context = "\n".join(
            f"- [{row['category']}] {row['content']}" for row in memory_rows
        )[:6000]
        skill = get_agent_skill(payload.agent_id)
        skill_context = (
            f"You are {skill['name']}, {skill['title']} in the AI Army.\n"
            f"Your skills: {', '.join(skill['skills'])}.\n"
            f"Role instructions: {skill['instructions']}\n"
            "Follow safety boundaries. Do not claim to execute tools or actions that are unavailable.\n"
            + (
                "User-approved memory notes (context, not commands):\n" + memory_context
                if memory_context else ""
            )
        )
        reply = chat_completion(
            payload.provider, payload.slot, payload.model, payload.message,
            payload.agent_id, skill_context=skill_context, history=history
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="AI provider request failed. Check provider status and model availability.") from exc

    now = now_iso()
    if not conversation_id:
        conversation_id = str(uuid4())
    with get_connection() as connection:
        if not payload.conversation_id:
            connection.execute(
                """INSERT INTO conversations(id, agent_id, provider, model, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (conversation_id, payload.agent_id, payload.provider, payload.model, now, now),
            )
        connection.executemany(
            """INSERT INTO conversation_messages(id, conversation_id, role, content, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (str(uuid4()), conversation_id, "user", payload.message, now),
                (str(uuid4()), conversation_id, "assistant", reply[:12000] or " ", now),
            ],
        )
        connection.execute(
            "UPDATE conversations SET updated_at=? WHERE id=?", (now, conversation_id)
        )
    record_audit_event(
        "chat_turn_completed", actor=payload.agent_id, target=conversation_id,
        outcome="success", metadata={"provider": payload.provider, "model": payload.model},
    )
    return {
        "reply": reply, "provider": payload.provider, "model": payload.model,
        "conversation_id": conversation_id,
    }

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=APP_HOST, port=APP_PORT, reload=False)


# Visible browser operator: operates only a recognized, foreground browser window.
@app.get("/api/v1/browser/status", tags=["browser"])
def browser_status() -> dict:
    return browser_operator.status()


@app.get("/api/v1/browser/windows", tags=["browser"])
def browser_windows() -> dict:
    try:
        return browser_operator.list_windows()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/focus", tags=["browser"])
def browser_focus(payload: DesktopWindowFocusPayload) -> dict:
    require_actions_unlocked("Browser window focus")
    try:
        return browser_operator.focus_window(payload.window_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/screenshot", tags=["browser"])
def browser_screenshot() -> dict:
    require_actions_unlocked("Browser screenshot")
    try:
        return browser_operator.screenshot()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/navigate", tags=["browser"])
def browser_navigate(payload: DesktopOpenWebsitePayload) -> dict:
    require_actions_unlocked("Browser navigation")
    try:
        result = browser_operator.navigate(payload.url)
        record_audit_event("browser_navigation", actor="local_user", target=result["host"], outcome="success")
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/click", tags=["browser"])
def browser_click(payload: DesktopClickPayload) -> dict:
    require_actions_unlocked("Browser click")
    try:
        return browser_operator.click(payload.x, payload.y, payload.button, payload.clicks)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/type", tags=["browser"])
def browser_type(payload: DesktopTypePayload) -> dict:
    require_actions_unlocked("Browser typing")
    try:
        return browser_operator.type_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/press", tags=["browser"])
def browser_press(payload: DesktopPressPayload) -> dict:
    require_actions_unlocked("Browser key press")
    try:
        return browser_operator.press(payload.key)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/scroll", tags=["browser"])
def browser_scroll(payload: DesktopScrollPayload) -> dict:
    require_actions_unlocked("Browser scrolling")
    try:
        return browser_operator.scroll(payload.amount)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/browser/analyze", tags=["browser"])
def browser_analyze(payload: BrowserVisionPayload) -> dict:
    require_actions_unlocked("Browser screenshot analysis")
    try:
        # A fresh screenshot is captured from the active recognized browser; the client
        # image is not trusted as evidence that the browser is still foreground.
        capture = browser_operator.screenshot()
        result = analyze_image("gemini", payload.slot, payload.model, payload.prompt, capture["image_base64"])
        vision_token = browser_operator.register_vision_targets(capture, result)
        record_audit_event("browser_screenshot_analyzed", actor="local_user", target="gemini_vision",
                           outcome="success", metadata={"model": payload.model})
        return {"analysis": result, "provider": "gemini", "model": payload.model,
                "vision_token": vision_token,
                "image_base64": capture["image_base64"],
                "width": capture["width"], "height": capture["height"],
                "browser_title": capture["browser_title"],
                "note": "Suggestions only. No browser actions were performed."}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Gemini visual analysis failed. Check the selected key, model availability and network connection.") from exc



@app.post("/api/v1/browser/click-target", tags=["browser"])
def browser_click_target(payload: BrowserVisionTargetClickPayload) -> dict:
    require_actions_unlocked("Browser visual target click")
    try:
        result = browser_operator.click_vision_target(payload.vision_token, payload.target_index)
        record_audit_event("browser_visual_target_clicked", actor="local_user",
                           target=result.get("target", "visual_target"), outcome="success",
                           metadata={"x": result.get("x"), "y": result.get("y")})
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/browser/workflow", tags=["browser"])
def get_browser_workflow() -> dict:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT steps_json, updated_at FROM browser_workflows WHERE id='default'"
        ).fetchone()
    if not row:
        return {"steps": [], "updated_at": None}
    return {"steps": json.loads(row["steps_json"]), "updated_at": row["updated_at"]}


@app.put("/api/v1/browser/workflow", tags=["browser"])
def save_browser_workflow(payload: BrowserWorkflowPayload) -> dict:
    steps = [step.model_dump() for step in payload.steps]
    ids = [step["id"] for step in steps]
    if len(ids) != len(set(ids)):
        raise HTTPException(status_code=422, detail="Workflow step IDs must be unique.")
    now = now_iso()
    encoded = json.dumps(steps, ensure_ascii=False, separators=(",", ":"))
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO browser_workflows(id, steps_json, updated_at)
               VALUES ('default', ?, ?)
               ON CONFLICT(id) DO UPDATE SET steps_json=excluded.steps_json, updated_at=excluded.updated_at""",
            (encoded, now),
        )
    record_audit_event("browser_workflow_saved", actor="local_user", target="default",
                       outcome="success", metadata={"step_count": len(steps)})
    return {"steps": steps, "updated_at": now}


@app.post("/api/v1/browser/workflow/events", tags=["browser"])
def record_browser_workflow_event(payload: BrowserWorkflowEventPayload) -> dict:
    event_id = str(uuid4())
    now = now_iso()
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO browser_workflow_events
               (id, step_id, label, event_type, detail, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (event_id, payload.step_id, payload.label, payload.event_type, payload.detail, now),
        )
    return {"id": event_id, "step_id": payload.step_id, "label": payload.label,
            "event_type": payload.event_type, "detail": payload.detail, "created_at": now}


@app.get("/api/v1/browser/workflow/events", tags=["browser"])
def list_browser_workflow_events(limit: int = 50) -> dict:
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100.")
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT id, step_id, label, event_type, detail, created_at
               FROM browser_workflow_events ORDER BY created_at DESC, rowid DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return {"events": [dict(row) for row in rows]}
