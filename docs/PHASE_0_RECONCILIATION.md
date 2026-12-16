# AI Army — Phase 0 Repository Reconciliation

**Date:** 2026-12-16  
**Branch:** main  
**Audited head before this report:** `5cc9d9e19c74800aa670bbfae18f746a85ec842d`  
**Approved architecture:** `docs/APPROVED_MASTER_SPECIFICATION.md`  
**Phase:** 0 — specification freeze and repository reconciliation  
**Application-code changes in this phase:** NONE

## 1. Executive finding

The repository is not an empty scaffold. It already contains a substantial local Windows foundation:

- Root launcher, pinned runtime dependencies, FastAPI backend, responsive dashboard and SQLite.
- Nine YAML agent profiles and one prompt-level agent skill pack.
- Groq/Gemini chat and image analysis, FALCON plan generation, saved plans and sequential model-only task runs.
- Local session protection, audit events, versioned SQLite migrations through schema version 10.
- Scoped-memory storage foundation with five access scopes.
- Desktop and visible-browser operators, Gemini screenshot suggestions, safe workspace file-edit proposals, restricted terminal runner, editor discovery and workspace selection.
- Shared core composition root, agent catalogue, routing policy, tool catalogue, registry, Windows adapters, permission engine and short-lived approval tickets.

The product is still a foundation, not the approved complete AI operating system. Agent cards are profiles, not nine independent always-on agents. Current FALCON runs are sequential model-only steps and cannot call PC/browser/terminal tools. Existing routes have not all been migrated through the central registry. Skill packages, complete memory lifecycle, voice, scheduler execution, first-run wizard, and complete dashboard integration remain unfinished.

## 2. Snapshot facts verified from current files

| Item | Verified snapshot |
|---|---|
| Repository | `mateenfasial06-png/aiteampc` |
| Default branch | `main` |
| Last commit before this report | `5cc9d9e19c74800aa670bbfae18f746a85ec842d` |
| Runtime requirements | 7 pinned packages in root `requirements.txt` |
| Agent profiles | 9 in `config/agent_registry.yaml` |
| Prompt skill pack | `skills/agent_skills.yaml` |
| Database schema | `SCHEMA_VERSION = 10` in backend database module |
| Memory scopes | user, agent_private, team_shared, project, knowledge |
| Registered shared-core actions | Loaded at backend startup via `CoreApplication.create()` |
| API route count | 80 route decorators found in `apps/backend/app/main.py` |
| External app API connectors | Disabled by current product decision |
| Default model concurrency | 1 |
| Desktop/browser | Disabled until explicitly enabled |
| Voice | Disabled; push-to-talk is the target |
| Trading | Research + paper trading only |
| Memory | Local-first |

The older `docs/FULL_PROJECT_AUDIT.md` describes earlier migration state and older CI run metadata. Its references to migrations 1–7 are stale: the current database source declares schema version 10 and migrations 8–10 add browser workflow and scoped memory tables. Treat that audit as historical until refreshed after the implementation work.

## 3. Existing files/modules to KEEP and EXTEND

### 3.1 Root and configuration

| Existing path | Decision | Reason / planned work |
|---|---|---|
| `main.py` | KEEP | Existing single launcher. Extend only for validated setup/diagnostics when designed. |
| `requirements.txt` | KEEP | Seven pinned runtime packages. Do not add optional packages before feature implementation. |
| `README.md` | UPDATE LATER | Keep installation instructions; align final capabilities and status after implementation. |
| `AI_ARMY_MASTER_REQUIREMENTS.md` | KEEP + UPDATE STATUS APPENDIX | Preserve user requirements; keep status separate from frozen product requirements. |
| `.gitignore` | KEEP + REVIEW | Ensure local data, keys, memory, logs, backups and model artifacts remain excluded. |
| `config/master_config.example.yaml` | KEEP + EXTEND | Existing local-first, loopback, resource, operator, voice and memory defaults. Add validated model/memory/skill settings without secrets. |
| `config/agent_registry.yaml` | KEEP + EXTEND | Canonical nine-role registry; avoid a second Python agent registry. |
| `config/permissions.yaml` | KEEP + CONSOLIDATE | Existing role allowlists and approval rules; central engine must become authoritative. |
| `config/task_router.yaml` | KEEP + EXTEND | Existing specialist routing and plan limits. |
| `config/tool_catalog.yaml` | KEEP + EXTEND | Existing capability declarations; must match actually registered adapters. |
| `config/scheduler.yaml` | KEEP | Safe disabled-by-default scheduler configuration. |
| `config/skills.yaml` | CREATE ONLY IF NEEDED | First inspect loader needs; do not create a duplicate of the package registry. Prefer one canonical skill registry. |
| `config/model_routing.yaml` | ADD | Canonical task-to-provider/model policy, fallbacks, capabilities and budgets. |
| `config/memory.yaml` | ADD | Retention, retrieval, consolidation and local storage policy. |
| `config/resource_limits.yaml` | ADD | Central bounded resource and task limits if not already represented in master config. |
| `config/privacy.yaml` | ADD | Data classification, secret exclusions, export and backup defaults. |

### 3.2 Existing agent and skill configuration

| Existing path | Decision | Reason / planned work |
|---|---|---|
| `config/agent_registry.yaml` | KEEP | One authoritative list of nine identities and role metadata. |
| `apps/backend/app/agents.py` | KEEP / ADAPT | Existing API profile loader; migrate it to consume the canonical catalogue without breaking API response compatibility. |
| `core/agents/catalog.py` | KEEP / ADAPT | Existing core loader; remove divergent validation/normalization by sharing one schema/loader. |
| `skills/agent_skills.yaml` | KEEP DURING MIGRATION | Current prompt-level role skill pack. It is not a modular skill marketplace and grants no tool permissions. |
| `apps/backend/app/skill_loader.py` | KEEP DURING MIGRATION | Existing run-engine prompt loader. Later replace its internal source with the canonical skill registry, preserving a compatibility interface until all callers migrate. |
| `agents/<agent_id>/profile.yaml` | ADD | Nine data-only profiles only if needed to separate persona/instructions from central registry. Avoid duplicating fields already canonical in `agent_registry.yaml`; define clear ownership before creation. |
| `agents/<agent_id>/instructions.md` | ADD | Nine detailed mission, workflow, handoff, output and quality instruction files. These must not grant permissions. |
| `skills/<department>/<skill_id>/...` | ADD GRADUALLY | Versioned skill packages with manifest, instructions, workflow, schemas, quality checks and permission declarations. Do not generate empty folders for every catalogue item. |

### 3.3 Existing backend modules

| Existing path | Decision | Planned responsibility |
|---|---|---|
| `apps/backend/app/main.py` | KEEP / REFACTOR IN PLACE | Retain API contract and routes; progressively delegate tool-capable operations to core services. Do not create a second API application. |
| `apps/backend/app/database.py` | KEEP / MIGRATE | Preserve migrations 1–10 and user data. Add only incremental migrations for approved schema additions. |
| `apps/backend/app/schemas.py` | KEEP / EXTEND | Central request/response validation; avoid duplicate Pydantic contracts. |
| `apps/backend/app/providers.py` | KEEP / ADAPT | Current Groq/Gemini calls, keyring and Gemini vision. Introduce model manager as a routing layer around providers, not a replacement provider implementation. |
| `apps/backend/app/orchestration.py` | KEEP DURING MIGRATION | Current FALCON draft-plan generation. Move orchestration logic into core in stages, preserving API behavior. |
| `apps/backend/app/run_engine.py` | KEEP / EXTEND | Current persistent sequential model-only worker. Add structured tool handoffs only after policy/approval integration is complete. |
| `apps/backend/app/desktop_control.py` | KEEP | Existing opt-in Windows desktop adapter. Keep platform validation and independent argument checks. |
| `apps/backend/app/browser_operator.py` | KEEP | Existing visible-browser controls and screenshot-bound visual approval. Do not replace with hidden browser/profile access. |
| `apps/backend/app/file_editor.py` | KEEP | Existing workspace-scoped diff/approval/backup/restore proposal implementation. |
| `apps/backend/app/terminal_runner.py` | KEEP | Existing allowlisted, approved, bounded terminal execution. |
| `apps/backend/app/workspace.py` | KEEP | Existing selected workspace and file inventory. |
| `apps/backend/app/development_tools.py` | KEEP | Existing editor/CLI discovery and launch. |
| `apps/backend/app/pc_scanner.py` | KEEP | Read-only hardware/software/device inventory. |
| `apps/backend/app/resource_manager.py` | KEEP / EXTEND | Existing conservative resource estimates; add measured capability only after target PC scan. |
| `apps/backend/app/session_security.py` | KEEP | Existing local session and origin protection. |
| `apps/backend/app/safety.py` | KEEP / UNIFY | Existing emergency-stop state; reconcile with core policy/runtime so there is one authoritative stop state. |
| `apps/backend/app/config.py` | KEEP | Existing path and runtime configuration. |
| `apps/backend/app/agents.py` | KEEP / ADAPT | Existing YAML profile loading; share schema with core catalogue. |

### 3.4 Existing shared core

| Existing path | Decision | Planned work |
|---|---|---|
| `core/contracts.py` | KEEP + EXTEND | Canonical typed task/tool/result/agent contracts. |
| `core/agents/catalog.py` | KEEP + UNIFY | One canonical profile loader/schema. |
| `core/events/bus.py` | KEEP + EXTEND | Task, tool, memory and system lifecycle events. |
| `core/knowledge/records.py` | KEEP + EXTEND | Source-aware knowledge record contracts. |
| `core/memory/scopes.py` | KEEP | Five access scopes; categories remain separate metadata. |
| `core/memory/store.py` | KEEP + HARDEN | Existing SQLite scoped CRUD. Add authorization tests, category validation, provenance/retention metadata, project assignment integration and safe retrieval. |
| `core/monitoring/health.py` | KEEP + EXTEND | Existing health contracts. |
| `core/orchestration/router.py` | KEEP + EXTEND | Existing routing config loader. |
| `core/permissions/approvals.py` | KEEP + HARDEN | Existing short-lived, single-use, request-bound approval tickets. Clarify lifecycle and restart behavior. |
| `core/permissions/policy.py` | KEEP + CENTRALIZE | Existing fail-closed policy. Ensure every tool-capable path uses it and that denied/approved semantics remain consistent. |
| `core/runtime/application.py` | KEEP | Existing composition root and startup registration. |
| `core/runtime/manager.py` | KEEP + EXTEND | Existing bounded worker executor and cooperative stop. |
| `core/tools/catalog.py` | KEEP | Existing capability declaration loader. |
| `core/tools/process_manager.py` | KEEP | Read-only AI Army process inspection. |
| `core/tools/registry.py` | KEEP + HARDEN | Existing central registry. Make it the only execution gateway for agent-originated tools. |
| `core/tools/windows_adapter.py` | KEEP + EXTEND | Existing wrappers around backend modules; do not create parallel desktop/browser/file/terminal adapters. |
| `core/projects/context.py` | KEEP + EXTEND | Existing project context; integrate actual project assignment and access control. |
| `core/recovery/policy.py` | KEEP + EXTEND | Recovery decisions and safe restart policy. |
| `core/scheduler/engine.py` | KEEP + COMPLETE LATER | Existing scheduler foundation; no job execution should be enabled until duplicate-job, timeout and approval safeguards are complete. |
| `core/voice/contracts.py` | KEEP | Voice data contracts; actual STT/TTS implementation remains future work. |

### 3.5 Dashboard

| Existing path | Decision | Planned work |
|---|---|---|
| `apps/dashboard/index.html` | KEEP / EXTEND | Preserve existing page shell and IDs; connect placeholders to real API state. |
| `apps/dashboard/styles.css` | KEEP / EXTEND | Preserve visual language; add approved final views and responsive states. |
| `apps/dashboard/app.js` | KEEP / REFACTOR | Preserve current API behavior; centralize API helpers/state and connect core registry, skills and memory. |
| `apps/dashboard/assets/` | KEEP | Reuse assets; add only needed approved agent visuals. |

## 4. Confirmed architectural gaps to address

1. **Two agent loaders:** backend `app/agents.py` and core `core/agents/catalog.py` read the same registry separately. Consolidate schema/validation without breaking callers.
2. **Prompt pack is not a skill engine:** `skills/agent_skills.yaml` and `skill_loader.py` supply role prompts, not independently installable skill packages. Build a package registry and compatibility bridge.
3. **Model-only orchestration:** `run_engine.py` passes text results between specialist steps but does not execute specialist tools. Add tool handoff only after central permission coverage.
4. **Partial central enforcement:** `core/tools/registry.py` applies the policy, but many existing API routes still call backend modules directly. Migrate each route or prove a separately safe user-only boundary; do not allow model output to call adapters directly.
5. **Approval tickets are in-memory:** current one-time tickets are held by `ApprovalGate`; decide whether persistence is needed. Any persistent ticket must remain short-lived, single-use, bound to exact arguments and invalidated safely on restart.
6. **Emergency-stop duplication:** backend safety, run-engine latch, desktop state and core policy each hold aspects of stop state. Unify state transitions and document unavoidable OS/provider interrupt limits.
7. **Memory is partial:** schema v10 has scoped entries and CRUD, but the full approved metadata, retention, consolidation, conflict handling and retrieval are not complete. The API's user view is privileged; agent project assignment is not yet integrated.
8. **Project service is partial:** existing context module is not yet a complete project lifecycle and assignment manager.
9. **Dashboard has preview/placeholders:** labels and status must reflect real backend capability; do not present demo UI as working functionality.
10. **Historical audit is stale:** refresh audit facts after Phase 0 and later milestones. Preserve old CI result as historical, not a current pass claim.
11. **No voice engine or complete scheduler:** contracts/config exist, but STT/TTS and safe recurring execution are not complete.
12. **No local model selection yet:** scan actual PC before any local runtime choice or installation.

## 5. File-by-file implementation plan

### Phase 1 — Core correctness and single source of truth
- `core/contracts.py`: extend contracts only where a real workflow requires them.
- `config/agent_registry.yaml`, `core/agents/catalog.py`, `apps/backend/app/agents.py`: unify agent schema/loader.
- `config/model_routing.yaml` [new], `core/models/manager.py` [new], `core/models/fallback.py` [new]: route existing providers by task and capability.
- `config/resource_limits.yaml` [new only if not consolidated into master config]: central bounded limits.
- `core/tools/registry.py`, `core/permissions/policy.py`, `core/permissions/approvals.py`, `core/tools/windows_adapter.py`, `apps/backend/app/main.py`: close all agent-originated bypasses and route tool execution through one policy gateway.
- `apps/backend/app/safety.py`, `apps/backend/app/run_engine.py`, `core/runtime/application.py`, `core/runtime/manager.py`: unify emergency stop and cancellation semantics.
- `apps/backend/app/database.py`: additive migrations only; no reset/rebuild.

### Phase 2 — Agent workflow and handoffs
- `agents/<agent_id>/instructions.md` [new, nine files]: detailed agent missions and output contracts.
- `core/orchestration/planner.py` [new only if not folded into existing orchestration], `dispatcher.py`, `handoff.py`, `reviewer.py` [new]: structured plans, dispatch, handoff and review.
- `apps/backend/app/run_engine.py`: extend current persistent sequential engine to structured agent results, dependencies, deadlines, budgets and tool requests.
- `core/events/bus.py`: publish lifecycle events for dashboard and audit.

### Phase 3 — Skill packages
- `skills/agent_skills.yaml`: retain as compatibility data until migration is complete.
- `apps/backend/app/skill_loader.py`: change to call canonical registry behind existing API.
- `core/skills/registry.py`, `loader.py`, `validator.py`, `installer.py` [new]: package discovery, schema validation, version checks and controlled install/disable.
- `skills/<department>/<skill_id>/` [add incrementally]: package manifest, instructions, workflow, I/O schema, permissions, quality checks and references.
- `config/tool_catalog.yaml` and `config/permissions.yaml`: tool declarations and authority remain separate from skill instructions.

### Phase 4 — Memory and knowledge completion
- `apps/backend/app/database.py`: additive migration beyond schema 10 for required metadata/indexes only after schema design.
- `core/memory/store.py`: preserve existing store and data; add validation, metadata, retention and scope enforcement.
- `core/memory/manager.py`, `retrieval.py`, `consolidation.py`, `privacy.py` [new]: lifecycle, search, deduplication/conflict handling and privacy policy.
- `core/knowledge/store.py`, `sources.py` [new]: source-aware knowledge persistence and citation metadata.
- `apps/backend/app/main.py`, `schemas.py`: scoped API endpoints and user controls.
- `apps/dashboard/app.js`, `index.html`, `styles.css`: memory search, edit, archive/delete, provenance and scope labels.

### Phase 5 — PC/browser/project operations
- Keep existing desktop, browser, workspace, editor, file editor and terminal modules.
- Extend `core/tools/windows_adapter.py` and migrate corresponding `main.py` routes through the registry.
- `core/projects/manager.py` [new only if existing context module cannot own lifecycle]: project assignment, permissions and project memory.
- Add new-file creation only with the same path checks, diff, backup and approval model.
- Do not add DOM scraping, credential extraction or app-specific private APIs.

### Phase 6 — Specialist skill content
- Populate approved coding, trading/finance, research, business, data, creative, e-commerce, marketing, productivity, security and system skill packages.
- TITAN remains research and paper-trading only. No exchange/broker credentials or live orders.
- Each skill package needs source, workflow, quality criteria, limitations and permission declarations before it is marked installed.

### Phase 7 — Voice and scheduler
- Keep `core/voice/contracts.py`; add STT/TTS/controller adapters only after hardware and language evaluation.
- Keep `config/scheduler.yaml`; complete `core/scheduler/engine.py` with persistent jobs, timezone handling, duplicate prevention, quiet hours, retry/timeouts, stop and approval rules.
- Prefer installed Windows speech voices first; no paid cloud voice by default.

### Phase 8 — Dashboard integration
- Keep existing dashboard shell.
- Replace preview/demo status with API-backed state.
- Add real Skills Library, Memory Center, System Monitor, Security Center, Voice and Scheduler views as the backend becomes operational.
- Keep emergency stop visible and make disabled/unsupported states explicit.

### Phase 9–10 — End-to-end safety and release verification
- Consolidate backend route, adapter, policy and approval coverage.
- Run the agreed consolidated tests after implementation milestones are complete.
- Verify clean Windows setup, real PC hardware, model provider failures, cancellation, data backup/restore, voice, dashboard and packaging.
- Create final ZIP only after actual target-PC acceptance.

## 6. Existing API surface to preserve and migrate

The current `apps/backend/app/main.py` contains 80 route decorators. Route groups include:

- Health, core status, core tool approvals and core execution.
- Scoped memory, legacy memories and skill/agent listing.
- FALCON plans, run queue, task CRUD.
- PC scan, resource status and emergency stop.
- Workspace selection, file listing/read, edit proposal/approval/apply/restore.
- Terminal command proposal/approval/run/cancel.
- Editor discovery and launch.
- Desktop window/screen/mouse/keyboard controls.
- Tool catalogue and legacy approval routes.
- Provider key status/save/test and chat.
- Visible browser window/navigation/click/type/scroll/vision.
- Browser workflow queue and workflow event history.

Do not rename/remove routes casually. Where a route is migrated to the central registry, preserve request/response compatibility or version the API deliberately.

## 7. Explicit non-goals and safety constraints

- No app-specific GitHub, Vercel, Gmail, WhatsApp, LinkedIn or other private API connectors.
- No password, OTP, cookie, refresh-token or private-key extraction.
- No unrestricted shell, silent file deletion, hidden browser automation or security bypass.
- No live trading, deposits, withdrawals, purchases or payments.
- No auto-installing all optional dependencies.
- No nine separate heavyweight models.
- No cloud memory by default.
- No claims of complete capability based solely on profile/skill labels or dashboard cards.

## 8. Phase 0 outcome and exit gate

**Deliverable:** this repository reconciliation and file-by-file implementation plan.

**Code changes:** none. Only this documentation report is added in Phase 0.

**Not yet done:** no tests, no Windows PC scan, no runtime changes, no skill package installation, no UI implementation, no ZIP.

**Next gate:** user reviews this reconciliation. After approval, begin Phase 1 in small, reviewable commits. Preserve existing data and behavior; no broad rewrite.
