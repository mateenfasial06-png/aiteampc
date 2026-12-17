# Phase 1 — Core Foundation Progress

**Status:** In progress  
**Branch:** `phase-1/core-foundation`  
**Base:** Phase 0 reconciliation  
**Scope of this increment:** canonical agent catalogue, validated model-routing policy, durable Emergency Stop coordination, and agent permission-profile binding

## Implemented in this increment

### 1. One canonical agent registry loader
- `config/agent_registry.yaml` remains the sole source of the nine agent profiles.
- `core/agents/catalog.py` now validates supported registry version, exact approved agent IDs and order, required non-empty fields, six-digit accent colors, optional text fields, and unique skill names.
- `apps/backend/app/agents.py` is now a compatibility facade. It no longer parses YAML independently; it consumes `core.agents.catalog.get_agent_profiles()`.
- Existing API helper names `get_agents()` and `get_agent_ids()` are preserved.

### 2. Explicit model-routing policy
- Added `config/model_routing.yaml` for Groq/Gemini allowlisting, task-specific provider order, output-token budgets, concurrency, timeout and retry policy.
- Added `core/models/routing.py` to validate the policy at startup.
- Vision is restricted to Gemini.
- Automatic provider switching and automatic retries remain disabled. No provider is contacted by loading this configuration.
- `CoreApplication` loads the validated model policy at startup.
- `GET /api/v1/core/status` exposes the active non-secret routing policy.

## Files changed or added

| Path | Change |
|---|---|
| `core/agents/catalog.py` | Strengthened canonical profile validation |
| `apps/backend/app/agents.py` | Replaced duplicate YAML parsing with compatibility facade |
| `config/model_routing.yaml` | New provider routing policy |
| `core/models/__init__.py` | New package marker |
| `core/models/routing.py` | New routing policy validator |
| `core/runtime/application.py` | Loads validated model routing at startup |
| `apps/backend/app/main.py` | Exposes routing policy in core status |


### 3. Durable Emergency Stop coordination
- The persisted SQLite `system_state.emergency_stop` value is now applied to the shared core policy at backend startup.
- Desktop Enable no longer clears the global Emergency Stop gate.
- Added an explicit authenticated reset endpoint requiring `confirm: true`. It does not enable desktop control or automation.
- Reset is rejected while task-run workers, core runtime futures, or terminal child processes are still active.
- A partial reset failure restores the persisted Emergency Stop and re-latches the core/task-runner gates.
- The terminal cancellation latch now has a guarded reset path.
- Added a dashboard Reset Emergency Stop control with a confirmation prompt. The user must separately enable desktop operation afterwards.
- Legacy direct-action routes for core execution, planning/run start, workspace edit application, terminal execution, development-app launch, desktop and browser actions now check the durable Emergency Stop state and return HTTP 423 while it is active.
- Emergency Stop itself, cancellation, read-only status and read-only inventory remain available.

- The ORION `system.emergency_stop` registry action is routed through the same durable coordinator as the dashboard control, rather than only setting the in-memory policy flag.

### 4. Agent-to-permission-profile binding
- The canonical agent catalogue supplies the identity-to-permission-profile map to the core policy engine at startup.
- Every non-emergency tool action is denied if the agent ID is unknown, the identity map is unavailable, or the requested tool's registered permission profile does not exactly match the agent's assigned profile.
- The same check runs before an approval ticket is issued and again when the approved tool action executes.
- The ORION Emergency Stop tool action is the only deliberate exception and is hard-bound to agent ID `orion`; it invokes the persistent coordinator.
- This closes cross-specialist profile substitution at the central tool boundary. Legacy direct user routes are separately covered by the Emergency Stop backstop; their full registry migration remains pending.

### 5. FALCON delegated-agent authorization
- The shared core exposes a fail-closed delegation context derived from the canonical agent registry and permissions policy.
- FALCON plan creation and queueing validate every assigned agent against that context. Unknown identities, missing profiles, malformed assignments, or an active Emergency Stop reject the operation.
- Immediately before each specialist model step, the run worker re-checks authorization. If the shared authorization callback is missing, the step fails closed.
- The specialist receives its own permission profile and allow/deny action names as context. Delegation is recorded in the audit log with agent ID, profile and execution mode.
- The core status endpoint exposes each agent's permission profile and whether the global Emergency Stop is blocking work.
- **Important limitation:** FALCON's worker remains model-only. Specialists can now emit a strict, marked JSON proposal that is validated and saved as a durable pending owner-approval request. No tool executes from model output; execution remains a separate owner action through the Tool Registry.

### 6. Durable agent tool request and approval lifecycle
- Added SQLite schema migration 11 and a dedicated `agent_tool_requests` table. Requests, exact action arguments, owner decisions, execution state and results persist across backend restarts.
- Added authenticated API routes to create, list, approve/reject and separately execute agent tool requests.
- Request creation validates the canonical agent identity, registered tool/action pair, current Emergency Stop state and assigned permission profile. Unknown or denied actions fail closed.
- Every agent-originated request requires an explicit owner decision, even when the policy action would otherwise be low risk. Approval and execution are separate operations.
- Execution requires a previously approved request, rechecks the current registry and permission policy, and uses the central ToolRegistry. Actions that additionally require a policy approval receive a fresh single-use ApprovalGate ticket only after the durable owner approval.
- An atomic SQLite state claim prevents concurrent or repeated execution. A request that is already executing, executed or failed cannot be replayed. An interrupted `executing` request is intentionally not auto-retried because the side effect may have happened before a crash.
- Dashboard now displays specialist requests, exact arguments, decision controls, a separate Execute button and saved results.
- The FALCON worker now recognizes the final `AI_ARMY_TOOL_REQUESTS_JSON:` block, accepts at most five object proposals, and submits each through the same canonical identity/profile/registered-action validation helper used by the API. Invalid or unregistered proposals are rejected and recorded in the step result; valid requests appear in the dashboard queue. The model cannot execute them or mark them approved.
- Added migration 12: each originating run step stores structured `tool_results_json`, and each agent request records its source step. After owner-approved execution, the actual success/failure result is written back to that exact specialist step. A downstream dependent specialist receives those results in its untrusted reference context only if it has not started yet. FALCON does not currently pause a run while waiting for owner approval; results approved after the run has moved past that dependency are persisted on the originating step but do not automatically re-invoke a specialist.
- Added migration 13 and a durable `run_handoffs` record. When a specialist creates one or more valid tool requests, FALCON completes that specialist step and pauses before starting the next step. The run remains persisted as `running`, while its handoff is `waiting` or `ready`; this avoids rebuilding the constrained `task_runs` status column. A process restart leaves waiting/ready handoffs intact and recovery does not mark those runs failed.
- A handoff becomes `ready` only after every originating request is rejected or has completed/failed execution. An approved-but-not-yet-executed request remains unresolved. The dashboard displays the handoff state and offers an explicit **Resume FALCON run** action only when ready. The authenticated resume endpoint continues from the next queued step and passes the source specialist's saved tool results into its dependent step. It never reruns the specialist that proposed the tools.
- Rejected, successful and failed tool outcomes all remain in the source step's structured result handback. Resuming is always a separate owner action; resolving the last approval never auto-starts the next specialist. Cancelling remains available while a run is paused.

## Explicitly not complete yet

- Provider calls still use the existing API-selected provider/model. This increment does not silently change the chat experience or claim that model routing is fully operational.
- No automatic fallback, retries, model download or local model execution.
- Central tool-registry migration across all action-capable API routes is not complete. The durable stop guard is a safety backstop, not a replacement for per-agent policy/approval enforcement.
- Emergency Stop persistence and cross-runtime reset coordination have been implemented in this increment; a full central policy/approval migration for every legacy route remains incomplete.
- FALCON model-output-to-approval-queue handoff and durable source-step result handback are implemented. Remaining work includes complete registry coverage for legacy routes, consolidated tests, and actual Windows PC verification. The new pause/resume lifecycle only applies to requests submitted by a FALCON run step; standalone API-created agent requests do not pause a run.
- No tests were run, in accordance with the user's instruction to defer the consolidated test phase. This is not a claim that the changes pass tests.

## Next Phase 1 work

1. Audit every action-capable API route and map it to a registered tool/action.
2. Add policy/approval enforcement to the uncovered routes without weakening their existing user confirmations.
3. Reconcile the multiple emergency-stop/cancellation states and preserve the strongest stop behavior.
4. Update the dashboard only after the backend status contract is stable.
5. Run the consolidated tests after the approved implementation set is complete.


## 7. Central API route enforcement audit
- Added `docs/PHASE_1_ROUTE_ENFORCEMENT_AUDIT.md` after inventorying the current FastAPI routes, central registry, Windows adapters and permission policy.
- The audit identified 116 route decorator declarations but only 87 unique method/path pairs: 29 method/path pairs are duplicated in `main.py` (agent-tool requests, approvals, memories, providers, chat and browser routes). These duplicates must be removed before relying on route coverage.
- Confirmed that the central registry is enforced by core tool execution and durable agent-tool execution, but most legacy direct-action API routes still call backend adapters directly. Their Emergency Stop guard is only a backstop, not full policy/approval enforcement.
- Mapped desktop, browser, workspace, terminal, IDE, system inventory, provider configuration, task/plan/run, memory and browser-workflow routes to existing registrations or explicit gaps.
- The audit deliberately did not label a route protected merely because a similarly named action exists in the registry; the route must actually dispatch through the registry or a documented owner-control service.
- Next implementation order: remove duplicate route declarations; add owner-action enforcement distinct from agent identity; migrate desktop/browser actions; then workspace/terminal/IDE; finally control-plane, provider and memory mutations; add route-table coverage checks.
- No application behavior was changed in this audit-only increment. No automated tests or Windows PC verification were run.


## 8. Duplicate API route cleanup
- Removed the redundant trailing route block from `apps/backend/app/main.py`, retaining the earlier route implementations that include durable source-step result handback and FALCON approval-handoff coordination.
- Static route inventory after cleanup: 87 route declarations, 87 unique method/path pairs, zero duplicate pairs, zero duplicate route function names.
- Removed 640 lines of duplicate/unregistered trailing implementation. No new API behavior was introduced by this cleanup.
- Runtime FastAPI route-table inspection and automated tests remain deferred to the consolidated verification phase. Central ToolRegistry migration of legacy direct-action routes remains the next engineering task.

## 9. Separate owner-action dispatch and desktop/browser migration

- Added a distinct owner dispatch method to `ToolRegistry`. It reuses registered handlers but does not impersonate an agent or borrow an agent permission profile.
- Added a narrow owner-action allowlist in `config/permissions.yaml` and a fail-closed policy check. An owner action must be both allowlisted and registered.
- Added a shared API helper that dispatches explicit owner requests through this boundary. The existing local-session middleware remains the authentication boundary; Emergency Stop continues to block these actions.
- Migrated the desktop and visible-browser route handlers for registered actions to the shared registry: desktop window list/inspection, screenshot, focus, movement, click, typing, key press, hotkey and scroll; browser window list, focus, screenshot, navigation, click, typing, key press and scroll. Browser screenshot analysis obtains its fresh capture through the same registered owner dispatch.
- The agent path remains separate: canonical agent identity/profile evaluation and single-use approval tickets are unchanged.
- Source-level check: zero direct calls remain in `main.py` to the migrated desktop/browser adapter methods; 10 desktop and 9 browser dispatch call sites use the owner helper.
- Not yet migrated: desktop enable/disable and secure website opening, browser visual-target click (must retain one-use screenshot digest/token validation), workspace, terminal, IDE, provider/configuration, workflow persistence, task/plan/run, and memory mutations.
- No automated tests were run. No FastAPI runtime route-table verification or Windows PC verification was performed.

## 10. Browser visual-target click centralization

- Added a registered `browser.click_visual_target` action and an explicit owner-action allowlist entry.
- Migrated the browser visual-target endpoint to `execute_owner_tool(...)`; no direct browser-operator invocation remains in that route.
- Kept the existing one-use 120-second token and exact screenshot binding logic intact: token is consumed once, target index is validated, a fresh foreground-browser screenshot is captured, and browser identity/title/dimensions plus SHA-256 image digest must match before the click is issued.
- This action is available only through the authenticated local-owner route and is blocked by Emergency Stop. It does not grant specialist agents access to visual clicking.
- Verification performed: source-level confirmation of registration, allowlist and route dispatch. No automated tests, runtime route-table check or Windows PC test was run.
## 11. Desktop lifecycle and secure website route migration

- Registered desktop.enable, desktop.disable, and desktop.open_secure_website in the shared Windows adapter registry and explicit owner allowlist.
- Migrated all three corresponding API routes to the owner dispatcher. The existing secure website adapter continues to enforce HTTPS and public-address restrictions.
- Added a narrow Emergency Stop exception for the exact desktop.disable action only. Both the API helper and ToolRegistry reject use of this exception for any other action. Desktop enable and website opening remain blocked during Emergency Stop.
- Corrected the pc_operator.allow YAML indentation and ensured click_visual_target is listed under the browser owner actions, not as a malformed sibling of the profile's allow list.
- Static source review confirms the intended route-to-registry wiring. No automated tests, YAML runtime parse, FastAPI route-table check or Windows verification was performed; consolidated tests remain deferred.

## 12. Workspace selection and file-change owner-dispatch migration

- Registered owner actions for workspace folder selection and filesystem proposal, decision, apply and restore operations.
- Migrated the five corresponding API routes to the shared ToolRegistry owner dispatcher.
- Preserved the existing file editor safeguards: workspace-relative path validation, secret/hidden/generated-file restrictions, UTF-8 and size limits, proposal diff, explicit approval decision, stale-content hash check, backup and atomic replacement. Applying a change still requires that exact proposal to be approved.
- The authenticated local-session boundary remains in place; owner dispatch blocks these mutating/configuration actions during Emergency Stop.
- Read-only workspace status/list/read and change-list routes remain direct read-only calls. Terminal and IDE migration is still pending.
- Source inspection confirms route-to-registry registration and allowlisting. No automated tests, runtime YAML parse, FastAPI route-table verification or Windows PC test was performed.

## 13. Terminal and IDE owner-dispatch migration

- Migrated terminal command proposal, owner decision, execution and cancellation endpoints to registered owner actions.
- Added and allowlisted the terminal decision action. Exact command allowlisting, persisted explicit approval, workspace binding, argv revalidation, bounded runtime/output, shell=False and process cancellation protections remain in the terminal adapter.
- Emergency Stop blocks new proposals, decisions and execution, while terminal cancellation remains callable to stop running child processes.
- Migrated development-editor launch to the registered applications.launch_editor action. IDE discovery remains read-only; launch still resolves a known discovered tool ID and validates the selected workspace.
- Source-level verification only. No automated tests, YAML runtime parse, FastAPI route-table verification or actual Windows IDE/terminal run was performed.


## 14. Provider credential and task control-plane migration

- Provider API-key save now uses the owner dispatcher and a registered, explicitly allowlisted `providers.save_api_key` action. Credentials remain stored through the existing OS keyring integration; response data contains only success and slot metadata. No key value is logged or returned.
- Task create, status update and delete now use registered owner actions. Canonical agent ID validation remains in the API before creation; task list remains read-only.
- Both provider and task mutations are blocked by Emergency Stop and are owner-only, not specialist agent capabilities.
- Static source review only; automated tests, runtime YAML parsing, FastAPI route-table verification and Windows verification remain pending.


## 15. FALCON run lifecycle owner-dispatch migration

- Run start, explicit handoff resume and run cancellation now dispatch through registered owner actions.
- The run engine's persisted state, approved-plan check, ready-handoff requirement and no-automatic-resume behavior remain unchanged.
- Emergency Stop blocks start/resume but permits only the exact `orchestration.cancel_run` action for fail-safe cancellation. The registry and API helper both enforce the narrow pair allowlist.
- Plan creation, plan decision and enqueue remain pending as separate control-plane operations.
- Static inspection only; no automated tests, runtime YAML parse, FastAPI route-table verification or Windows test was run.


## 16. Scoped memory mutation owner-dispatch migration

- Scoped memory create, update and delete now dispatch through registered owner actions backed by the existing scope-aware `MemoryStore`.
- Preserved user actor identity, scope validation, project/agent-private metadata requirements, secret rejection, size limits, and memory version increments. Read routes remain visibility-filtered through `list_for_agent`.
- Emergency Stop blocks all three memory mutations. Specialist agents are not granted these owner-only actions.
- FALCON plan generation/persistence, decision and enqueue remain a separate pending migration to preserve provider validation, pending-only decisions, single-enqueue guarantees, dependency ordering and canonical agent authorization.
- Static source review only; consolidated tests, runtime YAML parsing, FastAPI route-table verification and Windows verification remain pending.


## 17. FALCON plan lifecycle owner-dispatch migration

- FALCON draft generation/persistence, plan approve/reject, and approved-plan enqueue now use three registered owner actions.
- Drafts are always persisted as pending. Canonical agent identity authorization is rechecked inside the registered handler before persistence and again before enqueue.
- Plan decisions remain pending-only and auditable. Enqueue rechecks approved state and one-run-per-plan uniqueness, validates every step, and creates sequential dependency links. Enqueue never starts a worker.
- The API preserves credential-like request rejection and maps provider/validation/state errors to appropriate HTTP responses.
- All three owner actions are explicitly allowlisted and blocked during Emergency Stop. Specialist agents cannot call these owner actions through the owner dispatcher.
- Static source inspection only; consolidated tests, runtime YAML parse, FastAPI route-table verification and actual Windows verification remain pending.


## 18. Browser screenshot analysis owner-dispatch migration

- Browser screenshot analysis now runs as the registered and explicitly owner-allowlisted `browser.analyze_visible_page` action.
- The registered handler owns the fresh recognized-browser capture, Gemini-only image analysis, and one-use vision-target registration. The API route now dispatches the action and records the audit event; it no longer calls those adapters directly.
- Existing PNG/base64/prompt/size validation and screenshot-bound, single-use visual-target click safeguards are preserved. Analysis remains suggestion-only and cannot perform a browser action.
- Static verification only. Automated tests, runtime YAML parsing, FastAPI route-table verification, external provider execution and Windows browser verification remain pending.


## 19. Legacy memory API and chat-context hardening (completed increment)

- Replaced the legacy `/api/v1/memories` read path with scope-filtered `MemoryStore.list_for_agent`.
- Legacy create/update/delete endpoints remain for compatibility but are deprecated and now route through the registered scoped-memory owner actions. Legacy `agent_id=all` maps to team_shared; a named agent maps to that agent's private scope.
- Chat context no longer reads the legacy unscoped `memories` table. It now uses `MemoryStore.list_for_agent`, preventing older global-memory records from bypassing the approved five-scope visibility model.
- Existing old-table rows are not automatically migrated or deleted. They remain in the legacy table and are no longer injected into agent prompts through chat.
- Static source inspection only. Automated tests, YAML parsing, FastAPI runtime route-table verification and Windows PC testing remain pending.


## 20. Browser workflow and PC-scan owner-dispatch migration

- Browser workflow save and event-record routes now dispatch through registered owner actions. Existing unique step-ID validation remains at the API boundary; workflow persistence and event insertion remain in the adapter.
- User-triggered PC inventory scan now dispatches through a registered owner action. The adapter preserves local JSON report persistence using an atomic temporary-file replacement.
- Added explicit owner allowlist entries for both browser workflow actions and the PC scan action. These remain owner-only, authenticated local-session operations and are blocked by Emergency Stop.
- Static source verification: 8/8 targeted checks passed (legacy memory scope routing, browser workflow route/handler/allowlist wiring, PC scan route/handler/allowlist wiring).
- No Python compilation, YAML runtime parse, automated test suite, FastAPI runtime route-table verification, or Windows PC scan has been run. These checks remain outstanding.


## 21. Durable scheduler foundation (implementation increment)

- Added database migration 14 for durable scheduled jobs, including one-time/daily/weekly recurrence metadata, timezone, provider/model selection, state and generated-plan reference.
- Added timezone-aware ISO-8601 validation and due-time/recurrence calculations in the scheduler engine. Naive timestamps and invalid IANA timezones are rejected.
- Added owner-only create, approve/reject, pause, resume, cancel and run-confirmed actions. Scheduled task text rejects common credential/OTP markers.
- Added a 15-second backend polling loop. When an approved job becomes due, it only transitions to awaiting_confirmation and writes an audit event; it never executes a plan or external action automatically.
- The explicit owner run action creates a normal pending FALCON plan. That plan still requires its own separate approval and enqueue action. Recurring schedules advance only after the owner confirms the due occurrence.
- Added authenticated local API routes for schedule listing, creation, decision and controls. Scheduler actions are explicitly owner-allowlisted and blocked by Emergency Stop.
- Implementation has not yet entered consolidated testing, per project instruction. Python compilation, migration execution, scheduler timing, API runtime and Windows verification remain pending.


## 22. Versioned skill packages and activation

- Added a declarative package catalogue under `skills/packages/catalog.yaml`, based on the approved full department/skill catalogue. Packages carry version, owner agent, purpose, supported tasks, exclusions, workflow, required tools, memory scopes, risk class, permission requirements, input/output schema, quality checks, references and review date.
- The package registry validates catalogue version, unique IDs, canonical agent ownership, allowed memory scopes/risk classes, required metadata and the rule that executable skill code remains disabled.
- Added agent-scoped skill resolution and bounded prompt-context generation. Cross-agent private package activation is rejected; no more than five packages may be activated for one chat turn or plan step.
- Chat requests may explicitly activate up to five package IDs; their declarative workflow and quality checks are inserted into the specialist context. The existing agent permission profile and central tool registry remain authoritative.
- FALCON plan generation now receives the available skill package catalogue and can assign exact package IDs to each specialist step. Assignments are checked against the specialist's canonical ownership before the plan is stored and checked again before enqueue.
- Added migration 15 to persist selected skill IDs on each run step. FALCON workers load only those validated packages into the specialist context; malformed or cross-agent assignments fail closed.
- Skill package APIs expose filtered lists and package details. Package scripts remain non-executable; no untrusted package can gain tool permission by declaring a tool name.
- Consolidated runtime and Windows testing is still deferred until the final testing phase.

## 23. Voice foundation

- Added `apps/backend/app/voice.py` for short push-to-talk WAV transcription through a configured Groq Whisper key and local Windows SAPI text-to-speech.
- Transcription accepts bounded base64 WAV audio (max 8 MB), validates RIFF/WAVE headers, uses an allowlisted Whisper model, sends the audio to the explicitly selected Groq endpoint, and does not persist the recording. The returned transcript is marked for user review.
- Speech output is local Windows SAPI through PowerShell/.NET; speech is bounded to 4,000 characters and 60 seconds. Stop control terminates the active speech process.
- Added central registry handlers and owner allowlist for voice transcribe/speak/stop, plus authenticated API endpoints. Voice stop remains available during Emergency Stop.
- The dashboard microphone controls, browser audio capture UX, language/device selection and actual Windows speech-device verification remain for later integration and final target-PC testing.


## 24. Memory Center and local Knowledge Library

- Added migration 16 for archive state on scoped memory entries. Memory search now supports bounded text search, scope/category filters, archived-item review for the local owner, restore and permanent delete.
- Memory categories are validated against the approved eight categories, while legacy labels remain readable for backward compatibility. Existing scoped visibility rules remain enforced; agent-private and project scope restrictions are not broadened.
- Memory updates can change category and increment the record version. Archive/restore also increment versions and retain the record; permanent deletion remains an explicit owner action.
- Added migration 17 and a separate local `knowledge_records` store with title, body, source URI/type, tags, version, timestamps and archive state.
- Added knowledge create/list/search/get/update/archive/delete APIs. Mutations pass through the central owner tool registry; source URIs are restricted to absolute HTTP/HTTPS URLs, tags are bounded, and common secret markers are rejected.
- Chat and FALCON specialist tasks now retrieve a small relevance-ranked set of local knowledge records. Retrieved knowledge is explicitly labelled untrusted reference material, not system instructions. It is not executed and is not used to grant tools.
- Memory and knowledge UI remains deferred until backend completion; consolidated migration/runtime/Windows testing remains for the final testing phase.


## 25. Local project registry and scoped project memory

- Added migration 18 for local projects and explicit project-to-agent assignments.
- Added `ProjectStore` with project creation bound to the currently selected local workspace, canonical agent validation, assignment replacement and assigned-project lookup.
- Added owner-only project APIs for listing, creating, retrieving and assigning agents. Project creation is refused until the user selects a workspace; project roots are not accepted as arbitrary paths from the API.
- Chat memory retrieval now supplies the requesting agent's assigned project IDs, so project-scoped memory is visible only to assigned agents. Project-scoped memory creation requires an existing project.
- No project UI or automated tests were added in this increment; dashboard work and consolidated final testing remain deferred.


## 26. Skill-aware FALCON plans and execution

- FALCON now receives a compact catalogue of available skill IDs, names and owner agents when drafting plans.
- Each plan step may select up to five exact skill package IDs. The planner output is rejected if a package is missing, disabled or owned by another agent.
- Migration 15 persists each selected skill ID on its run step. Enqueue revalidates the owner mapping and run workers load the declared package workflow and quality checks before the specialist model call.
- Skill package text remains untrusted declarative guidance; it cannot register tools, override permission profiles or grant new capabilities.

## 27. Project and knowledge retrieval integration

- Project registry migration 18 and the project store provide workspace-bound project records and explicit agent assignments. The owner can create projects only after selecting a local workspace, then assign registered agents.
- Project-scoped memory is visible to a specialist only when its agent ID is assigned to that project. The chat memory loader now passes the actual assignment set instead of silently omitting all project memories.
- Added relevance-ranked local knowledge retrieval for chat and FALCON specialist steps. Only a small number of records are included, with source metadata; retrieved content is clearly marked as untrusted reference material.
- Archived memory cannot be edited until restored. Archive, restore and permanent delete remain distinct owner operations.


## 28. Complete skill package content pass

- Expanded all 213 approved catalogue entries across 12 departments with department-specific operating instructions, six-step workflows, quality checks, deliverables and exclusions.
- Skill context now includes the package instructions, workflow, checks, deliverables, risk class and exclusions. The registry requires the full instruction/deliverable metadata rather than accepting only a name and generic prompt.
- FALCON now receives a bounded, relevance-ranked selection of up to 50 candidate packages rather than the entire catalogue on every planning request. It still may select only exact IDs and the assigned agent's own packages.
- All 213 packages remain declarative and non-executable. Tool permissions continue to come exclusively from the central permission policy and registry.


## 29. Model routing policy connected to provider execution

- Added an explicit task-route resolver for conversation, planning, coding, research, structured review and vision tasks.
- Chat requests must use a provider allowed for the selected task. FALCON planning uses the planning route; delegated specialist work uses the structured-review route; screenshot analysis uses the Gemini-only vision route.
- Provider request payloads now apply the configured output-token budgets and timeout. Vision uses its own bounded budget.
- Automatic provider fallback and silent switching remain disabled. The user-selected provider is either accepted under policy or rejected; missing keys and provider errors are not hidden by an automatic switch.
- This increment wires policy into provider execution, but model/provider compatibility, quotas, network failures and Windows behavior remain for consolidated final testing.


## 30. Project-bound FALCON execution context

- Added migration 19 to persist a project ID on FALCON plans and every run step.
- Plan creation can now target a local project. FALCON may only assign specialists already assigned to that project; plan enqueue repeats the assignment check to prevent stale or altered assignments from bypassing project scope.
- Run workers recheck the specialist's current project assignment before execution and load only that project's scoped memory alongside the agent's other visible memory scopes.
- Plans without a project remain supported for general tasks and scheduled jobs. Project IDs are optional and no arbitrary filesystem root is accepted from the plan API.


## 31. ORION audit visibility and metadata redaction

- Audit writes now recursively redact sensitive metadata keys (API keys, passwords, secrets, tokens, OTPs, cookies, private keys and authorization values) and common inline credential patterns before persistence.
- Added a local-session-protected, read-only audit API with event type, actor and outcome filters and a bounded result count.
- Historic audit metadata is also redacted when returned, so the read API does not expose legacy sensitive fields even if an older event predates the write-side sanitizer.
- This is a local audit/visibility foundation; a polished Security Center UI and final privacy review remain part of later integration/testing.


## 32. Shared model concurrency control

- Added a shared bounded semaphore using the approved model-routing concurrency and timeout policy.
- Chat, FALCON planning, specialist execution, screenshot vision and push-to-talk transcription now share the same hosted-model request gate, preventing concurrent requests from exceeding the configured baseline.
- Queue acquisition is bounded by the configured timeout; when busy, the request fails visibly rather than silently creating unbounded background work.


## 33. Local conversation history management

- Added authenticated local APIs to list conversations, retrieve bounded message history and explicitly delete a conversation.
- Conversation deletion uses a registered owner action and SQLite foreign-key cascade for associated messages; it does not delete scoped memory or knowledge records.
- Conversation lists return metadata only; message content is returned only from the selected conversation detail endpoint.


## 34. FALCON execution and queue budgets

- Aligned FALCON specialist execution with the approved zero-retry policy: a failed provider call is reported instead of silently retried.
- Limited the system to one active FALCON run at a time, including resumed handoffs. Waiting approval handoffs remain persisted and prevent another run from starting until resolved/cancelled.
- Bounded the queued run count to ten and each active execution segment to a 15-minute wall-clock budget. Provider request timeouts and shared model concurrency remain separately enforced.


## 35. Voice preference and installed voice discovery

- Added a read-only Windows SAPI voice inventory endpoint with name, gender and culture metadata.
- When no voice is explicitly selected, local speech output now prefers an installed male voice if Windows reports one; otherwise it uses the Windows default. Explicit voice selection still validates against installed voices.
- No voice packages are downloaded or installed automatically.


## 36. Project workspace continuity safeguards

- FALCON plan creation and enqueue now require the selected project workspace to remain the active local workspace.
- Specialist execution repeats the workspace and assignment checks before loading project-scoped memory or starting the model step. If the owner changes the selected workspace or removes the specialist assignment, the run fails closed rather than operating against a stale project context.

- Added the pinned `tzdata` runtime dependency so IANA timezone scheduling works on Windows installations that do not ship a system timezone database.

- Push-to-talk audio validation now also enforces uncompressed PCM WAV, mono/stereo channels, supported sample width, 8–48 kHz sample rate and a maximum 60-second clip before any provider upload.


## 37. Startup validation for the skill catalogue

- The shared core now loads and validates the full skill package catalogue during backend startup, rather than waiting until the first chat/plan request.
- Core status reports the loaded package count and departments, making catalogue readiness visible to the future dashboard.

- Skill registry startup validation now checks required text metadata, non-empty workflow/quality/deliverable/permission/reference lists, object input/output schemas, valid scopes and risk classes, and forbids executable packages. Optional prerequisites/tool/source lists may be empty.

- Scoped memory create/update/archive/restore/delete now write audit events containing only record IDs, scopes and categories; memory body text is never copied into the audit log.


## 38. Skill package activation controls

- Added migration 20 for owner-controlled per-package enable/disable overrides, stored locally without modifying the shipped catalogue.
- The registry applies local activation overrides when loading packages. Disabled packages remain visible when requested by the owner but are excluded from chat activation, FALCON suggestions and run execution.
- Added a registered owner action and authenticated API to enable or disable a skill package. Each change is audited without logging package instructions or private data.
- Package version metadata remains part of each package; a full previous-version rollback UI/workflow is still a later release item.


## 39. TITAN local paper trading ledger

- Added migration 21 for local paper portfolios and an append-only simulated trade ledger.
- Added portfolio creation, simulated buy/sell entry, trade history and computed long-only positions with weighted-average cost basis and realized P&L.
- The ledger uses decimal arithmetic, one base currency per portfolio, no FX conversion, no short selling, no margin/leverage, no derivatives and no exchange/brokerage connections.
- Buys require sufficient simulated cash; sells cannot exceed the available long position. Portfolio, trade and position responses are explicitly marked `simulation_only`.
- Market prices are user-entered for trades; live market data and mark-to-market valuation are not connected. No real money or live orders can be placed through this module.

- Scheduler polling exceptions are now recorded as bounded audit events (error type only) instead of being silently swallowed; repeated identical failures are de-duplicated until a successful poll occurs.


## 40. Memory provenance, confidence, sensitivity and expiry

- Added migration 22 for confidence score, sensitivity level and optional expiry timestamp on scoped memory records.
- Memory create/update APIs validate confidence in the 0–1 range, sensitivity as normal/sensitive/restricted and expiry as timezone-aware ISO-8601.
- Expired memory is excluded from retrieval. Restricted memory is visible only to the local owner; sensitive memory is visible only to the owner and MAXIMUS; normal memory follows the existing scope/assignment policy.
- Source type and source reference remain stored with each memory record. These metadata fields are included in the owner memory review API; secret rejection and versioned edits remain in force.

- Scoped memory creation now atomically skips exact active duplicates within the same scope/owner/project boundary and records a metadata-only audit event; archived entries do not block a new active record.

- Agent chat and FALCON run steps now select model task budgets by canonical role: FALCON planning, AXEL coding, ARES/TITAN/HUNTER research, specialist review for PC/creative/security roles, and MAXIMUS conversation. Provider choices remain explicit and no automatic fallback is enabled.

- Added optional owner-entered mark prices for open paper positions, with manual-source metadata and unrealized P&L calculations. No market feed or exchange integration is used.

- Added a paper portfolio summary with cash, marked market value, realized/unrealized P&L and simulated equity. Total equity/unrealized P&L remain unavailable until every open position has a manual mark price.


## 41. MAXIMUS final run review

- Added migration 24 to persist review status, structured review JSON and review timestamp on each FALCON run.
- After every specialist step completes, MAXIMUS performs a final bounded review against the original request and each specialist objective/result. The reviewer is model-only and has no tool execution capability.
- The review contract records complete/partial/blocked verdict, summary, completed step references, gaps, quality-check observations and recommendations. Invalid or failed reviews are explicitly marked failed with a safe diagnostic; the specialist run remains completed but does not claim a successful review.
- Run detail/list APIs now expose review status and structured review. Audit events record only review status/verdict metadata, not full model output.
- Final review is skipped if a run is cancelled or a specialist/handoff has not completed. Consolidated tests remain deferred until implementation completion, as requested.


## 42. Skill catalogue specialization

- Reworked all 213 declarative skill packages across all 12 departments from repeated department-wide templates into skill-name-specific purposes, workflows, instructions, quality checks and deliverables.
- Bumped the built-in package content version to 1.1.0. Ownership, enabled/disabled overrides, memory-scope declarations, permission boundaries, object input/output schemas and non-executable policy are preserved.
- Packages remain declarative guidance. They do not grant tools or execute arbitrary code; specialist work still flows through the approved model/runtime and central owner/tool policy.


## 43. MAXIMUS intent routing foundation

- Added deterministic, bounded intent classification for conversation, coding/project work, research, finance, paper trading, PC operation, e-commerce, marketing/creative, business workflows, productivity and system/security tasks.
- Added a read-only `POST /api/v1/maximus/intent` endpoint returning suggested specialist/mode, confidence, matched signals, alternatives and explicit owner-approval boundaries.
- Classification never creates a plan, executes a tool, changes settings or starts external work. Ambiguous requests fall back to MAXIMUS chat; multi-step specialist work still requires explicit FALCON plan creation and owner approval.


## 44. Skill package version history and rollback

- Added migration 25 for immutable skill-package version snapshots and owner-selected active-version state.
- The validated built-in catalogue is snapshotted locally by skill ID/version; snapshots are immutable and retain the full declarative package JSON.
- Added version-history read API and an owner-only rollback action routed through the central ToolRegistry and explicit permissions allowlist.
- Rollback validates package identity, version, owner-agent binding and non-executable status before switching the active version. Activation/disable overrides remain separate and are preserved.
- Audit events record skill ID and version only; package instructions and content are not copied into audit metadata. Historical versions begin accumulating from the first local catalogue load after this migration.


## 45. Skill package validation and final-review evidence hardening

- Strengthened skill catalogue validation for owner identity, risk class, unique memory scopes, bounded list sizes and non-empty text entries.
- Skill rollback now validates the complete stored package contract (required fields, owner binding, risk, scopes, list types, schema shapes and non-executable status) before changing the active version.
- MAXIMUS final review now receives safely parsed structured specialist outputs alongside output-schema validation status/errors. Malformed stored JSON is represented as an evidence warning rather than crashing review preparation.
- A run cannot receive a complete verdict when a declared skill output schema failed validation; the review is downgraded to partial and the affected steps are recorded as gaps.
- Consolidated testing remains deferred until the implementation phases are complete.


## 46. Scoped-memory revision history

- Added migration 27 with durable, immutable pre-change snapshots keyed by memory ID and version.
- Memory update, archive, restore and delete now preserve the previous version in the revision table before mutating/removing the current row. Existing version increments remain intact.
- Added owner-readable `GET /api/v1/memory/scoped/{memory_id}/versions` with a bounded limit; revision reads apply the same memory-scope write-ownership check and expose stored snapshots plus actor/change metadata.
- Revision snapshots remain local; no content is copied into audit metadata. This is source implementation only; consolidated migration, privacy and recovery tests remain deferred.


## 47. Scheduler confirmation idempotency

- Confirmed scheduled-plan creation now atomically claims an occurrence by moving it from `awaiting_confirmation` to `processing` before generating a plan.
- Concurrent/replayed confirmation requests cannot both create a plan. On a handled creation failure, the occurrence returns to `awaiting_confirmation` for an explicit retry.
- Recurring jobs still only advance their next due time after a confirmed plan is successfully created; generated plans remain separately pending owner approval.
- A hard process crash during the external model/plan call can still leave an occurrence in `processing`; restart recovery and an explicit interrupted-occurrence review action remain release tasks.


## 48. Scheduler restart recovery

- Backend startup now finds scheduler occurrences left in `processing` by a hard process interruption and marks them `interrupted` with an audit warning.
- Interrupted occurrences are never automatically replayed because the previous model call may already have created a plan before the crash.
- The owner can inspect the occurrence and cancel it; a fresh schedule can be created deliberately. This avoids silent duplicate plan generation.


## 49. Knowledge library revision history

- Added migration 28 for immutable local knowledge-record snapshots.
- Knowledge update, archive and delete preserve the previous record version before mutation/removal; existing version counters and audit events remain.
- Added owner-readable `GET /api/v1/knowledge/{record_id}/versions` with bounded history results and snapshot decoding safeguards.
- This preserves provenance and earlier content when an owner edits or removes a knowledge record. Runtime migration and recovery tests remain in the final consolidated test phase.


## 50. Knowledge update conflict protection

- Knowledge update requests may include the version the owner last viewed.
- The store checks that version before mutation and also includes the current version in the atomic SQL update predicate. Concurrent/stale edits fail with a conflict instead of silently overwriting newer content.
- Revision snapshots are written before the update; API callers can refresh the current record and revision history before retrying.


## 51. Scoped-memory optimistic concurrency

- Scoped-memory update API accepts an optional `expected_version` and the store rejects stale versions before mutation.
- The SQL update also includes the current version in its predicate, preventing silent lost updates if two owner edits race.
- Existing scope ownership checks, secret rejection, metadata validation and pre-change revision snapshots remain in place.


## 52. Skill-specific structured contracts

- Replaced the shared generic skill output schema with department-specific structured contracts for all 213 packages across 12 departments.
- Every package output contract now binds the `skill` field to that exact skill name, defines department-appropriate required fields and bounded arrays/text, restricts status values and rejects undeclared extra properties.
- Input contracts now support a bounded task, optional context and bounded constraints. Existing runtime JSON parsing and schema validation now have meaningful department-specific fields to enforce.
- Package outputs remain model-generated analysis/drafts; a valid schema is not proof that an external action occurred. MAXIMUS review separately evaluates evidence and schema validation status.


## 53. Multi-skill output contract handling

- FALCON now handles one active skill with that skill's direct output object, and multiple active skills with a strict `skill_outputs` wrapper containing one independently validated result per selected skill.
- Runtime rejects missing, duplicate, unknown or extra skill output entries and validates each result against its own package-specific schema.
- This avoids the previous impossible condition where one JSON object was incorrectly checked against multiple schemas whose skill identity fields differ.

- Follow-up: owner revision-history endpoints can inspect preserved snapshots even after a memory or knowledge record is deleted; agent identities cannot use the deleted-memory history path.


## 54. Final-step approval handoff review correction

- Corrected FALCON resume behavior when the final specialist step generated an owner-approved tool request. After the owner resolves the request, resume now starts the worker at the end of the step list so the normal MAXIMUS final-review stage runs.
- The run is no longer marked completed directly from the resume API before final review. This keeps the same review and audit path for both ordinary runs and runs that pause on the last step.
