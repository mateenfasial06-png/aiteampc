# Phase 1 — Central Tool Registry / API Route Enforcement Audit

**Status:** Audit complete; duplicate route cleanup committed; enforcement migration not yet complete  
**Branch:** `phase-1/core-foundation`  
**Audit source:** Current `apps/backend/app/main.py`, `core/tools/windows_adapter.py`, `core/tools/registry.py`, `core/permissions/policy.py`, and `config/permissions.yaml`.

## Executive findings

- The initial inventory found **116 route decorator declarations representing 87 unique method/path pairs**.
- The 29 duplicate declarations (agent tool requests, approvals, memories, provider endpoints, chat, and browser endpoints) were removed from the redundant trailing block. The retained definitions are the earlier implementations, including the newer source-step handback and run-handoff coordination logic.
- Post-cleanup static inventory confirms **87 declarations, 87 unique method/path pairs, zero duplicate route pairs, and zero duplicate route function names**.
- The central `ToolRegistry` is the only current execution boundary that combines registration, canonical agent/profile matching, allow/deny policy, Emergency Stop, and single-use approval tickets.
- `POST /api/v1/core/execute` and the approved agent-tool-request execution endpoint use that registry.
- Most legacy desktop/browser/workspace/terminal/IDE endpoints still invoke adapter modules directly. Their Emergency Stop guard is a useful backstop, but it does **not** enforce registered-action coverage, agent profile policy, or central approval semantics.
- Several mutating control-plane endpoints (workspace selection, provider-key updates, task CRUD, browser workflow persistence, memory writes) are not registered as executable tools. Some have their own validation or approval lifecycle; those controls must be preserved rather than replaced with a generic bypass.
- This audit makes no claim that the legacy routes are secured by the registry. The next implementation increment must migrate them in small, verified groups.

## Registry coverage map

| API area | Existing registered actions | Direct-route gap / required treatment |
|---|---|---|
| Core tool execution | `POST /core/execute`; approval ticket issuance via core gate | Already uses ToolRegistry. Keep ORION Emergency Stop as the sole explicit exception and keep the durable stop coordinator. |
| Desktop operator | `desktop.capture_screen`, `inspect_visible_window`, `list_windows`, `focus_window`, `switch_application`, `move_mouse`, `click`, `type_text`, `press_key`, `hotkey`, `scroll` | Direct API routes call `desktop_control` themselves. Enable/disable and secure website opening also need explicit registered action definitions or documented owner-control exceptions. |
| Browser operator | `browser.list_browser_windows`, `focus_browser`, `capture_browser`, `navigate_public_https`, `click`, `type_text`, `press_key`, `scroll` | Direct API routes bypass the registry. Screenshot analysis and vision-target click have no corresponding executable registrations yet. Preserve fresh foreground-window and vision-token validation. |
| Workspace/files | `filesystem.list_workspace`, `read_workspace_file`, `propose_file_edit`, `apply_approved_edit`, `propose_restore` | Direct routes bypass registry. Workspace selection is not registered. Preserve path validation, proposal/decision lifecycle, stale-file checks, and backups. |
| Terminal | `terminal.propose_command`, `run_approved_command`, `cancel_command` | Direct routes bypass registry. Preserve exact allowlisted command, saved workspace, owner decision, timeout, output limit, and process cancellation checks. |
| Development applications | `applications.discover_installed_editors`, `launch_editor` | Discovery is read-only; launch route directly invokes adapter despite registry entry. Preserve fresh scan and workspace validation. |
| System/process inventory | `system.read_hardware_inventory`, `read_resource_usage`, `processes.list_ai_army_processes`, `inspect_process`, `system.emergency_stop` | PC scan currently also writes a local report; emergency-stop API uses the durable coordinator. Distinguish read-only inventory from state-changing actions. |
| Provider configuration | No provider-key action registration | Key update is a sensitive configuration mutation. Keep OS secure credential storage and add a narrowly scoped owner-only registered control action; never expose key material in status/audit responses. |
| Tasks / plans / runs | No matching task CRUD or plan-control registrations | These are orchestration/control-plane mutations. Define explicit actions and owner approval semantics; preserve plan approval, run start/resume, and cancellation behavior. |
| Memory | Scoped memory service and legacy memory CRUD | Memory service has its own scope checks; legacy CRUD writes directly to SQLite. Consolidate behind the scoped store or register equivalent constrained actions. |
| Browser workflow persistence | No matching workflow-save/event registrations | These mutate local workflow configuration/history. Add bounded schema validation and explicit local-owner actions; do not confuse workflow recording with live browser execution. |

## Current direct-action API inventory

The following API families have route-level direct adapter calls and must be routed through the central enforcement boundary or explicitly designated owner-control paths:

- Desktop: `/desktop/enable`, `/desktop/disable`, `/desktop/open-website`, `/desktop/focus`, `/desktop/screenshot`, `/desktop/move`, `/desktop/click`, `/desktop/type`, `/desktop/press`, `/desktop/hotkey`, `/desktop/scroll`.
- Browser: `/browser/focus`, `/browser/screenshot`, `/browser/navigate`, `/browser/click`, `/browser/type`, `/browser/press`, `/browser/scroll`, `/browser/analyze`, `/browser/click-target`.
- Workspace: `/workspace/select`, `/workspace/changes/{change_id}/apply`; read/proposal routes still need consistent registry auditing even when their side effects are limited.
- Terminal: `/terminal/propose`, `/terminal/commands/{command_id}/run`, `/terminal/cancel`; exact command approval remains an additional safety gate.
- Development: `/development-tools/launch`.
- System: `/system/pc-scan`, `/system/emergency-stop`, `/system/emergency-stop/reset`.
- Provider/configuration, tasks, memories, and browser-workflow write routes also need explicit control-plane classification, not silent exemption.

The route inventory intentionally distinguishes *registered* from *actually enforced*: a matching action in `windows_adapter.py` does not protect a legacy API route that calls its module directly.

## Required migration order

1. Remove the 29 duplicate route declarations and re-audit the final FastAPI route table.
2. Add a central owner-action authorization/dispatch path that checks the registered action, current Emergency Stop, and approval policy. Owner-initiated API actions must not be misrepresented as model-originated agent actions.
3. Migrate desktop and browser live actions first. Keep owner confirmation, foreground-window checks, fresh screenshots, and vision-token checks.
4. Migrate workspace apply, terminal run, and IDE launch while retaining their existing domain-specific approvals and validation.
5. Add explicit narrow registrations for missing owner-control actions (workspace selection, desktop enable/disable, provider key configuration, workflow persistence, and control-plane mutations) or keep them in a separately documented owner-only control service.
6. Consolidate memory writes through the scoped memory service; audit task/plan/run mutation semantics.
7. Add route-table coverage checks so a new action-capable route cannot be added without an enforcement classification.

## Safety invariants

- Emergency Stop, cancellation, read-only health/status, and safe inventory remain available as designed.
- No route may silently bypass Emergency Stop.
- Agent-originated actions must always use the canonical agent identity/profile and central policy.
- Owner-originated actions must be identified as owner actions, not forged as an agent.
- Approval-required actions need a server-validated, single-use approval or an explicitly documented owner-confirmation contract.
- Existing exact-command approval, workspace scoping, path checks, file backups, and fresh visual-target validation remain mandatory.
- Never retry a side effect after an ambiguous crash state.
- No credentials, API keys, cookies, or tokens are returned in route inventory, status, or audit metadata.

## Verification status

- Static source inventory: complete.
- Duplicate method/path declarations: identified (29).
- Central enforcement migration: not yet performed.
- Automated tests: not run; consolidated testing remains deferred by the approved workflow.
- Windows PC verification: not performed.


## Duplicate-route cleanup (completed)
- Removed the redundant trailing duplicate route block from `apps/backend/app/main.py`; retained the first definitions and their newer handoff/result-handback behavior.
- Post-edit static parser result: 87 route declarations, 87 unique method/path pairs, 0 duplicate pairs, 0 duplicate route function names.
- This is source-level verification only. FastAPI runtime route-table inspection and automated tests remain pending in the consolidated test phase.

## Owner-action dispatcher and first route migration (completed increment)

- Added a distinct `ToolRegistry.execute_owner(...)` dispatch path. It does not fabricate an agent ID or evaluate an owner request against a specialist permission profile.
- Added `owner_actions` to `config/permissions.yaml` and a corresponding fail-closed `PolicyEngine.authorize_owner_action(tool, action)` check. An owner action must be explicitly listed and must also exist in the executable Tool Registry.
- The owner dispatcher is called only by API handlers behind the existing per-launch local-session middleware. It requires the route to mark the request as an explicit owner action; Emergency Stop blocks these actions. Agent-originated requests continue to use the separate agent identity/profile policy and ApprovalGate.
- Migrated the desktop and visible-browser route handlers for window listing/inspection, screenshot capture, focus, mouse movement, click, typing, key press, hotkey, scrolling, browser navigation and browser screenshot analysis to the shared registered handlers.
- Existing adapter-level safeguards remain in force, including desktop enabled state, Windows-only checks, browser foreground recognition, HTTPS/public-host validation, coordinate/key allowlists, and cancellation checkpoints.
- Intentionally not included in this first slice: desktop enable/disable and open-website controls; browser visual-target click; provider configuration; workspace, terminal, IDE, workflow, task/plan/run, and memory routes. These require their own narrow registered actions or separately documented owner-control contracts. Browser visual-target click still needs its one-use screenshot-token validation and a dedicated registered dispatch action before it can be marked migrated.
- The dispatcher is a local owner-control path, not an agent approval ticket. A route call is authenticated by the existing local session; this increment does not add a second modal confirmation for each individual desktop/browser action.

### Source-level verification for this increment

- Static source inspection found zero remaining direct calls in `main.py` to the migrated desktop/browser adapter methods.
- The shared owner dispatch helper is present; the registry owner method, policy check and YAML owner allowlist are present.
- The helper is used at 10 desktop call sites and 9 browser call sites (browser screenshot capture is also used by the screenshot-analysis route).
- This is not a runtime route-table check and not an automated test. Tests remain deferred; Windows behavior remains unverified.

## Browser visual-target click migration (completed increment)

- Registered `browser.click_visual_target` in the shared Windows tool adapter and added it to the owner-only browser action allowlist.
- Migrated `POST /api/v1/browser/click-target` to the same owner dispatcher used by the other browser actions.
- The registered handler calls the existing `browser_operator.click_vision_target` unchanged. It therefore preserves the short-lived, single-use token; token consumption before action; target-index validation; fresh foreground-browser screenshot; exact window/title/dimensions and SHA-256 screenshot digest comparison; and one click only after a successful match.
- No model-generated coordinates or client-provided screenshot are accepted by this route. The route still requires the authenticated local session and Emergency Stop remains enforced.
- Source inspection confirms the route no longer calls `browser_operator.click_vision_target` directly. Automated tests and Windows verification remain deferred.
## Desktop lifecycle and secure website route migration (completed increment)

- Registered owner-only desktop.enable, desktop.disable, and desktop.open_secure_website handlers in the shared Windows adapter registry.
- Migrated all three API routes to execute_owner_tool(...); enable no longer calls the adapter directly, and website opening retains the existing HTTPS-only/public-host validation in desktop_control.open_secure_website.
- Added a narrowly scoped Emergency Stop exception for desktop.disable only. The API helper rejects any other action attempting to use this exception, and the registry independently enforces the exact (desktop, disable) pair. This preserves fail-safe shutdown while preventing disable from becoming a general Emergency Stop bypass.
- Repaired the pc_operator.allow YAML list indentation so click_visual_target is no longer an invalid stray list item, and placed that capability under the browser owner allowlist (not the specialist profile).
- Source-level verification: route handlers use owner dispatch; lifecycle handlers are registered and allowlisted; only desktop disable may execute during Emergency Stop. YAML parsing and automated/runtime tests remain deferred, and Windows behavior is unverified.

## Workspace selection and file-change route migration (completed increment)

- Registered owner-only workspace selection and filesystem actions for proposing edits, deciding proposals, applying approved edits, and proposing restores.
- Migrated the corresponding five API routes to the shared owner dispatcher. Existing path validation, UTF-8/size limits, diff preview, explicit approve/reject decision, stale-content hash checks, atomic replacement and backup creation remain inside the existing workspace/file-editor adapters.
- File application remains a separate action and the adapter still refuses to apply anything unless that exact change record is approved. The owner dispatcher also requires the authenticated local session and blocks these actions during Emergency Stop.
- Read-only workspace status/list/read and change-list routes remain direct read-only calls; no file mutation occurs through those routes. Terminal and IDE routes are not part of this increment.
- Source inspection confirms the five mutation/configuration routes now dispatch through registered and owner-allowlisted actions. Automated tests, runtime YAML parsing, FastAPI route-table verification and Windows behavior remain unverified.

## Terminal and IDE owner-dispatch migration (completed increment)

- Migrated terminal proposal, explicit approve/reject decision, approved-command execution, and cancellation API routes to the shared owner dispatcher.
- Registered the terminal decision handler and explicitly owner-allowlisted all four terminal actions. Existing command IDs remain an internal allowlist; execution still requires a persisted approved proposal, unchanged selected workspace, exact argv revalidation, bounded timeout/output, shell=False, and cancellation latch.
- Emergency Stop continues to block proposal, decision and execution. The narrowly permitted terminal cancellation action remains callable during Emergency Stop so active child processes can be terminated.
- Migrated IDE launch to the registered applications.launch_editor owner action. The route still supplies only the selected workspace path; the adapter re-discovers the known IDE by opaque tool ID and validates workspace directories before launch. IDE discovery remains read-only.
- Source inspection confirms route dispatch and owner allowlists. Automated tests, YAML runtime parsing, FastAPI route-table verification and Windows execution remain unverified.


## Provider credential and task control-plane migration (completed increment)

- Migrated provider API-key writes to the authenticated owner dispatcher and registered the narrow `providers.save_api_key` action. The existing provider allowlist (Groq/Gemini), slot validation, non-empty key check and OS credential-store write remain in the provider adapter.
- The key is passed only in-process to the registered handler. The handler returns only a saved flag and slot number; it does not return, log, audit or expose the credential value. Provider status remains a read-only presence/count view.
- Migrated task create, status update and delete to registered owner actions. Agent identity is still validated against the canonical agent catalog before task creation. Task reads remain read-only direct database queries.
- Task and provider mutations are blocked while Emergency Stop is active through the shared owner dispatch gate. These actions are owner-only; they are not added to specialist agent capability allowlists.
- Source-level checks confirm route dispatch, registrations and explicit owner allowlists. Automated tests, YAML runtime parsing, FastAPI route-table verification and Windows runtime behavior remain unverified.


## FALCON run lifecycle owner-dispatch migration (completed increment)

- Migrated FALCON run start, explicit handoff resume and cancellation routes to registered owner actions.
- Start and resume remain blocked by Emergency Stop and retain the run engine's own queued/approved-plan and ready-handoff checks.
- Added a narrowly scoped Emergency Stop cancellation exception for exactly `orchestration.cancel_run`, alongside the existing `terminal.cancel_command`. Both the API helper and ToolRegistry check exact tool/action pairs; no other orchestration action can use this exception.
- Run listing remains read-only. Plan creation, plan decision and enqueue routes remain separate pending migration because they include model generation or durable dependency/run creation logic that must retain its existing validation and approval semantics.
- Source-level checks only; automated tests, YAML runtime parsing, FastAPI route-table verification and Windows execution remain unverified.


## Scoped memory mutation owner-dispatch migration (completed increment)

- Migrated scoped memory create, update and delete routes to the registered owner-action dispatcher.
- Registered exactly three owner actions backed by the existing `MemoryStore`; the scope model, user actor identity, secret rejection, content-size limits, owner-agent/project metadata checks, and version increments remain in the domain service.
- Memory reads remain read-only and continue using `MemoryStore.list_for_agent` visibility filtering. No broad direct SQL memory mutation was introduced.
- Memory mutations are blocked during Emergency Stop by the shared owner-action gate. These are owner operations and are not granted to specialist agents.
- Source-level verification only. Automated tests, runtime YAML parsing, FastAPI route-table verification and Windows execution remain unverified.

## Remaining plan lifecycle work

- FALCON plan generation still calls the configured provider directly after request sanitization and canonical agent validation; persistence is not yet a registered owner action.
- Plan approve/reject and approved-plan enqueue still mutate plan/run persistence directly. They remain pending because they need a shared handler preserving pending-only decisions, single-enqueue protection, dependency order, and canonical specialist authorization.


## FALCON plan lifecycle owner-dispatch migration (completed increment)

- Draft plan generation and persistence now use the registered `orchestration.create_plan` owner action. The route still rejects credential-like requests before provider invocation; the existing JSON/step schema validation remains in `generate_plan`.
- The registered handler requires the canonical agent-authorizer callback and validates every generated assignment before storing a plan in the pending state. Model output cannot approve or enqueue its own plan.
- Approve/reject decisions now use `orchestration.decide_plan`, retaining the atomic pending-only update and audit event.
- Approved-plan enqueue now uses `orchestration.enqueue_plan`. It rechecks approved state, single-enqueue protection, step count/shape, canonical agent authorization and sequential dependency links before creating the durable run. It only queues; it does not start execution.
- All three actions are owner-only, explicitly allowlisted, and blocked during Emergency Stop. Run start/resume/cancel remain separate actions with their existing controls.
- Source-level checks only. No automated tests, runtime YAML parsing, FastAPI route-table check or Windows PC verification was performed.


## Browser screenshot analysis owner-dispatch migration (completed increment)

- Registered `browser.analyze_visible_page` as a pc_operator-profile action and explicitly added it to the authenticated owner-action allowlist.
- Migrated the screenshot-analysis API route to the shared owner dispatcher. The route no longer directly calls the browser screenshot adapter, Gemini image-analysis provider, or vision-target token registration function.
- The registered handler captures a fresh screenshot from the recognized foreground browser, invokes the existing Gemini-only image analyzer, and registers suggested targets against that exact capture. Client-supplied screenshots are not accepted.
- Existing analysis constraints remain in the provider adapter: Gemini-only, prompt length bound, PNG/base64 validation, screenshot size limits, and no inferred credentials or automatic actions. Target clicks still require the existing short-lived, single-use token and fresh screenshot identity/digest match.
- Analysis remains suggestion-only; the registered action does not click or otherwise interact with the page.
- Source-level verification only. No automated tests, runtime YAML parsing, FastAPI route-table check, provider call, or Windows browser verification was performed.


## Follow-up correction: FALCON plan lifecycle and scoped memory routes

The later Phase 1 implementation supersedes earlier pending statements in the initial inventory above:
- FALCON plan generation/persistence, approve/reject, and approved-plan enqueue are now registered owner actions with canonical agent authorization, pending-only decisions, one-run-per-plan protection and sequential dependencies.
- Scoped memory create/update/delete use the registered owner dispatcher.
- Legacy `/api/v1/memories` routes were subsequently hardened: reads use scoped visibility; writes dispatch through scoped-memory owner actions; chat context now reads only scope-filtered MemoryStore entries. Legacy table contents are not automatically migrated.
- Browser screenshot analysis is also a registered, owner-allowlisted action; analysis is suggestion-only and target clicking retains single-use screenshot-bound validation.
- Remaining browser workflow persistence/event writes and several read-only or owner-control routes still require a final route-by-route classification. The initial inventory is historical and must not be read as current status.


## Follow-up: browser workflow and PC inventory controls

- Browser workflow save and event-record mutations now use registered owner actions with explicit allowlist entries. Read routes remain read-only.
- User-triggered PC inventory scanning and local report persistence now use a registered owner action and explicit owner allowlist entry.
- These changes are source-inspected only; runtime YAML validation, Python compilation, API route-table checks, automated tests and Windows behavior remain unverified.


## Follow-up: durable scheduler controls

- Scheduled-job creation, decisions, pause/resume/cancel and confirmed plan creation are registered owner actions with explicit allowlisting.
- A backend polling loop transitions approved due jobs to `awaiting_confirmation` only. It does not autonomously create or execute plans. The owner must confirm the occurrence; generated FALCON plans separately require normal approval and enqueue.
- Schedule listing is read-only. Runtime and Windows behavior remain unverified until the consolidated final test phase.


## Follow-up: scheduler and voice owner actions

- Scheduler create/decision/pause/resume/cancel/process-due/run-confirmed actions are owner-allowlisted and dispatched through the central owner registry. Due processing only requests confirmation; it does not auto-run a plan.
- Voice transcription, local speech output and stop are also owner-allowlisted. Voice stop is a narrowly enumerated Emergency Stop-safe action; transcription is an explicit user request that sends the selected WAV audio to Groq Whisper, and local speech output uses Windows SAPI.
- These routes require the local session middleware. Runtime route registration, microphone/device behavior, speech behavior and Windows verification are deferred to consolidated final testing.


## Current route status after subsequent migrations

- Core agent tool approval/execution endpoints use the central policy and ToolRegistry. Durable agent-originated requests remain owner-approved, separately executed and handoff-aware.
- Desktop, visible-browser, workspace/file-change, terminal/IDE, provider-key, task, FALCON plan/run, scoped-memory, browser-workflow, PC-scan, scheduler, voice, knowledge, project, skill activation, paper-trading and conversation deletion mutations now dispatch through registered owner actions with explicit allowlists.
- Emergency Stop activation/reset remain direct calls to the durable safety coordinator by design. Cancellation and voice-stop are narrowly enumerated Emergency Stop-safe actions. Read-only inventory/status/list/detail routes remain direct read-only operations.
- The older `/api/v1/approvals` and `/api/v1/memories` endpoints are deprecated compatibility surfaces; the durable agent-tool-request and scoped-memory APIs are the current flows. Legacy approval records are inert and do not execute tools.
- Source inspection and incremental code review only. Per the user's instruction, consolidated Python/YAML/API/SQLite/Windows tests are deferred until all implementation work is complete.
