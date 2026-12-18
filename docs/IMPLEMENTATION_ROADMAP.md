# AI Army — Approved Implementation Roadmap

**Status:** Approved plan; implementation not started by this specification commit.  
**Rule:** Audit and reuse existing code before adding files. Do not duplicate backend adapters or memory stores.

## Phase 0 — Specification freeze and repository reconciliation
- Publish approved master specification and supporting documents.
- Inventory existing files, routes, tables, skills, configs and tests.
- Mark each capability as existing, partial, missing, deprecated or duplicate.
- Map target architecture to actual repository paths.
- Produce a file-by-file change plan before coding.

**Exit gate:** User can review the complete file map and change list. No application code changed in this phase.

## Phase 1 — Core foundation and policy unification
- Complete central contracts and config validation.
- Consolidate agent catalogue and task/run records.
- Make all action-capable backend routes use the central tool registry/policy.
- Ensure adapter-level validation, audit and bounded execution.
- Preserve current auth, SQLite migrations and Emergency Stop.

**Exit gate:** No legacy action route bypasses central policy; existing data migrates safely.

## Phase 2 — Agent runtime and orchestration
- Complete MAXIMUS intent handling and FALCON plan/dispatch/handoff/review.
- Define structured agent task context and output contracts.
- Add dependency, retry, concurrency, time and delegation budgets.
- Preserve explicit start/approval for protected runs.
- Prevent loops and duplicate execution.

**Exit gate:** Multi-agent task flow demonstrably hands off results and verifies completion without unbounded execution.

## Phase 3 — Skill engine and all departments
- Implement skill schema, registry, loader and validator.
- Add the approved department packages from the Full Skill Catalogue.
- Map skill ownership, memory access and tool requirements.
- Add versioning, disable/rollback and quality checks.
- Keep untrusted executable extensions disabled by default.

**Exit gate:** Each enabled skill loads, executes a real bounded workflow and passes its declared checks.

## Phase 4 — Memory and knowledge
- Reconcile current memories table and scoped memory_entries.
- Implement eight categories and five scopes without duplicating permission systems.
- Add provenance, confidence, sensitivity, expiry and versioning.
- Add retrieval, deduplication, conflict handling and user Memory Center controls.
- Preserve old records with conservative migration.

**Exit gate:** Scope tests, secret rejection, migration preservation, retrieval and user review/delete flows verified.

## Phase 5 — PC, browser and development workflows
- Migrate desktop/browser/file/terminal actions to central registry.
- Complete app/IDE discovery and selected-project opening.
- Improve visual target freshness and action evidence.
- Add bounded project workflows and result verification.
- Preserve visible-only operation and explicit protected approvals.

**Exit gate:** Approved PC/browser tasks operate in selected context, log outcomes and stop safely.

## Phase 6 — Specialist department workflows
- Coding and software project workflows.
- Research and source verification.
- Business/public lead research and draft outreach.
- Finance analysis, market research and paper-trading simulator.
- Data, e-commerce and marketing workflows.
- Creative/media workflows.
- System health and recovery workflows.

**Exit gate:** Each department has demonstrable end-to-end examples and evidence.

## Phase 7 — Voice and scheduler
- Read-only hardware scan and compatibility assessment.
- Push-to-talk STT/TTS with visible microphone state and text fallback.
- Male-sounding voice preference where a suitable option exists.
- Scheduler with disabled-by-default jobs, bounded execution and audit.
- Notifications and interruption behaviour.

**Exit gate:** Voice and schedules can be enabled, interrupted, audited and disabled safely.

## Phase 8 — Dashboard completion
- Reconcile current dashboard before adding panels.
- Complete Home, Agents, Tasks, Projects, Skills, Memory, PC, Browser, Coding, Trading, Research, Business, Scheduler, System, Security and Settings pages.
- Connect every control to a real API result.
- Add accessible status, lightweight animations and responsive layouts.
- Keep Emergency Stop persistently visible.

**Exit gate:** No decorative/inert control is presented as operational.

## Phase 9 — Integration, security and recovery
- End-to-end integration across UI, API, core, tools, memory and model manager.
- Audit protected actions and approval expiry/replay protection.
- Validate backup/restore and interrupted task recovery.
- Verify resource limits, provider failure and cancellation.
- Review secrets, paths, browser restrictions and permissions.

**Exit gate:** All release-blocking safety and integration checks pass.

## Phase 10 — Consolidated verification and Windows release
- Run the consolidated automated suite after implementation is complete.
- Clean-install test on Windows 10.
- Scan actual CPU/RAM/GPU/VRAM/disk.
- Verify launch, shutdown, recovery and resource usage.
- Verify representative workflows across all nine agents and skill departments.
- Record limitations and known issues.
- Produce final user guide and ZIP only after target-PC acceptance.

**Exit gate:** Actual Windows PC verification passes; no false completion claims.

## Repository progress — 2026-12-17

The following Phase 1 work has been committed to `main`:
- Canonical nine-agent registry validation is shared by the API and core.
- Tool permission evaluation binds an agent to its configured permission profile.
- Emergency Stop cancels queued/running orchestration runs and blocks state-changing tools; a narrow allowlist of read-only inspection remains available.
- Desktop/browser inspection, focus, navigation, click/type/key/scroll, visual-target clicks, PC inventory, resource telemetry, editor discovery/launch, workspace reads/edits/apply/restore proposals and terminal propose/run/cancel routes now call the central Tool Registry.
- Dashboard controls obtain short-lived, exact-argument approval tickets before protected navigation, interaction, file apply, terminal execution and editor launch.
- Emergency Stop cancels queued/running task runs and blocks new consequential actions while allowing a narrow allowlist of inspection, proposal and cancellation operations.
- Core policy and approval-gate tests have been added; execution of the full test suite remains deferred to Phase 10 as requested.

Still pending in Phase 1:
- Action-specific fail-closed schemas now validate exact argument names, required fields, types, bounds, safe keys, URL rules and JSON depth/size before approval tickets are consumed.
- Registry execution now serializes host/UI/workspace operations, allows Emergency Stop and terminal cancellation to bypass that lock, and caps normalized JSON results at 16 MB. Terminal subprocesses retain their own 120-second timeout and 24 KB output cap.
- The authenticated Emergency Stop API now delegates to the same registered stop handler instead of duplicating its desktop, terminal and task-run cancellation steps. The remaining direct desktop enable/disable controls are deliberate user-only safety controls; they are not agent-callable tool actions.
- Cooperative per-tool budgets are now enforced at registry entry/exit, with deadline checkpoints in desktop typing/window enumeration, workspace traversal/file operations, PC inventory scans, editor discovery and managed-process inspection. These are cooperative deadlines, not unsafe thread-kill guarantees; terminal subprocesses continue to use their own hard process timeout.
- Still pending: audit remaining human-decision/status endpoints and confirm no alternate action path can bypass the registry; add final recovery and stress coverage in Phase 10.

These are partial implementation notes, not a Phase 1 exit-gate declaration.

## Change management

- Preserve current main branch history and user data.
- Use migrations, not database resets.
- Avoid duplicate requirements files and unnecessary helper scripts.
- Every new file must have a documented owner and purpose.
- Existing modules are reused or migrated; do not create parallel implementations.
- Keep runtime dependencies minimal and justified.
- Do not begin destructive changes without a recoverable plan.
- Tests are deliberately deferred until the approved feature set has been implemented, consistent with the user's project instruction; however, safety checks and implementation-time validation remain necessary to avoid accumulating broken code.


### API security audit boundary

- All non-health API requests pass through the per-launch local-session middleware; browser preflight is handled separately.
- Agent-capable desktop, browser, filesystem, terminal and application operations must use the shared Tool Registry.
- The following direct API operations are intentional user-only controls or human decisions, not agent-callable tool actions: Desktop Enable/Disable, workspace selection, workspace-change approve/reject, terminal-command approve/reject, and plan approve/reject. Keep them behind the local-session middleware and record an audit event for state-changing decisions.
- Emergency Stop may use its direct safety fallback only before the shared core is initialized; normal operation must use the registered emergency-stop handler and runtime cancellation.
- FALCON run start/cancel endpoints are user-triggered orchestration controls. They only start an approved, queued, model-only run; cancellation is cooperative and audited by the run engine.

### Phase 2 — bounded FALCON run execution update

- Sequential specialist handoffs now explicitly treat prior agent output as untrusted reference material and ask each specialist to report findings, uncertainty, evidence limits and a handoff note.
- Each run has a monotonic 600-second execution budget and a maximum of 17 provider calls (8 plan steps × 2 attempts, plus one independent completion review). Provider requests retain their own 35-second network timeout.
- Only one FALCON run may be active at a time; additional queued runs remain idle until the user starts them after the active run finishes.
- These limits bound new run work; they do not forcibly terminate an in-flight HTTP request. Cancellation remains cooperative and late results are discarded.
- Execution remains model-only: specialist steps cannot invoke PC, browser, terminal, messaging, purchasing or account-changing actions. Protected actions still require separate tool approvals.
- Automated tests have not been run; consolidated verification remains deferred until implementation is complete.

### Phase 2 — FALCON planning and completion-review update

- Draft plans now read the shared task-router policy, enforce its configured step limit, reject unknown or unroutable agent IDs, reject duplicate step titles and use a strict step schema that rejects extra fields.
- Run records now persist a structured completion review through database migration 11. FALCON independently reviews specialist outputs and returns a validated verdict, summary and explicit gaps.
- A run is marked completed only after the review is successfully parsed and validated. A needs_attention verdict remains visible in the run response with its gaps; it is not represented as a fully successful review.
- Run limits are 600 seconds and 17 provider calls (up to 16 specialist calls plus one completion review). Review failure fails the run rather than silently marking it complete.
- Added focused tests for plan validation and completion-review parsing; tests remain unexecuted until the final consolidated verification phase.


### Phase 2 — routing and capability validation update

- The shared task-router loader now fails closed on missing/invalid routing maps, unknown agent IDs, unsafe plan/handoff/retry/concurrency limits, or disabled review/explicit-start/stop-on-dependency-failure safeguards.
- FALCON receives the configured specialist routing map with canonical agent roles and declared capabilities before drafting a plan.
- Every proposed assignment is checked against both the canonical agent registry and the built-in skill pack; missing or empty capability definitions are rejected before the plan can be saved.
- Plan payloads now reject unexpected top-level fields as well as unexpected step fields.
- Added focused regression tests for incomplete specialist skill packs and unexpected plan fields. These tests have been added but deliberately not executed before the final verification phase.

- FALCON's maximum attempts per specialist step, total provider-call budget and concurrent-run limit are now derived from the validated shared router configuration rather than duplicated constants. With the current configuration this remains two attempts per step, 17 total calls including final review, and one active run.


### Phase 2 — persisted handoff review and live progress update

- Fixed the completion-review input to reload persisted specialist step results after execution; the reviewer no longer relies on the initial pre-execution SQLite snapshot.
- FALCON now refuses to begin its final review if any expected specialist result is missing or blank.
- Each successful specialist handoff records an audit event with step index/title, agent, attempt count and result length (not the full potentially sensitive result).
- Run snapshots and the runs API now expose progress totals, percentage, active specialist step and next queued/blocked step for dashboard polling.
- Added unit tests for progress summaries and empty-run handling. No tests or runtime checks have been executed; consolidated verification remains deferred.

- Run start now validates the persisted sequential dependency chain (contiguous step indexes, exact previous-step dependency, and queued/blocked initial states) before launching any worker. Corrupt or altered run state is rejected instead of partially executing.
- Added dependency-chain integrity regression tests; tests remain unexecuted pending final verification.


### Phase 2 — bounded provider retry policy

- FALCON now retries only transient transport failures and explicitly retryable HTTP responses (408, 409, 425, 429 and 5xx).
- Authentication/configuration errors, malformed responses and other non-transient failures stop the current specialist step without wasting remaining retry calls.
- Retry delays use a short capped exponential backoff, remain inside the overall run time budget, and can be interrupted immediately by the cancellation event.
- Added focused tests for transient and non-transient error classification. Tests remain unexecuted until the final verification phase.

### Phase 2 — explicit interrupted-run recovery

- Database migrations 12–13 add a durable recovery marker and a single-use completion-review attempt budget to task runs.
- On backend restart, an in-flight specialist step returns to queued; completed specialist results and the remaining dependency chain are preserved. The run is marked failed with recovery_state='interrupted', not silently resumed.
- A new authenticated local-user endpoint, POST /api/v1/runs/{run_id}/resume, permits resumption only when the source plan remains approved, no other run is active, the run carries the restart-interrupted marker, and persisted step states form a valid completed-prefix/pending-chain.
- Resumed workers skip completed steps and continue from the first queued step. Persisted per-step attempt counts are retained, so a restart does not reset specialist retry allowances.
- The completion-review call has a persisted single-use budget. If the process stops during that review, the review is not blindly repeated after restart; the user must create a new plan instead.
- Run snapshots expose recovery_state so the dashboard can distinguish restart-interrupted runs from ordinary failures.
- Added migration and resumable-state regression tests. Tests remain unexecuted until the final consolidated verification phase.
- Dashboard run cards now display persisted step progress and show a Resume interrupted run control only when the backend confirms that the recovery marker and review budget permit it. The control calls the explicit authenticated resume endpoint; ordinary failures never expose it.


### Phase 2 — bounded persistent memory context update

- Added one shared retrieval helper over the existing scoped `memory_entries` store; no parallel database or memory table was created.
- FALCON planning can now reference the user's approved user-scope notes plus team-shared and knowledge records. Specialist handoffs receive only team-shared and knowledge records; user-scope and other agents' private notes are not passed to specialists.
- Retrieved memory is explicitly labelled untrusted reference data, never policy or executable instructions. Retrieval is capped at 12 records, 600 characters per record and 4,000 characters total to bound prompt growth.
- Existing SQLite run-step records remain the durable handoff history. Completed specialist results survive restart and are reused on explicit recovery; no duplicate copy of potentially sensitive result text is added to memory.
- Project-scope retrieval remains unavailable to FALCON until stable project assignment/selection is implemented. Memory provenance/confidence/expiry and full Memory Center controls remain pending Phase 4.
- Tests have been added only where needed; no tests or runtime checks have been run. Consolidated verification remains deferred to Phase 10.


### Phase 2 / Phase 4 — project registry and assignment-aware memory update

- Added SQLite migration 14 with a durable `projects` registry and a normalized `project_agent_assignments` relation. Existing project-less plans are preserved with an empty project reference.
- Added local API routes to create/list/read projects and replace their assigned-agent set. Assignments are validated against the canonical nine-agent registry and audited without storing project content in audit metadata.
- FALCON plans can now carry an optional project ID. The planner receives the selected project's name, description, assigned agents and bounded project memory; generated specialist assignments are rejected unless the agent belongs to the project's allowed routing set.
- The project ID is persisted on the plan and loaded into specialist execution. Start and restart-resume revalidate that every planned specialist remains assigned; changing project assignments cannot silently authorize an old plan.
- Specialist retrieval includes project-scope records only when the specialist is explicitly assigned to that project. Other projects and unassigned specialists remain excluded. Project memory writes require an existing project, preventing orphaned records.
- Dashboard now supports project creation, agent assignment editing, project selection during FALCON planning, and scoped memory creation/edit/delete using the existing scoped-memory store. Memory changes and project-linked plans are audited without copying memory contents into audit logs.
- Added regression tests for migration 14, project CRUD/assignment integrity, project memory visibility, unknown-project rejection, FALCON project context and unassigned-agent rejection. Tests remain unexecuted as requested; no runtime verification has been performed.
- Remaining work at the time of this update: connect project records to a selected local workspace root, add project archive/restore, and implement provenance/confidence/expiry/version history plus full Memory Center controls. Workspace binding and archive/restore were completed in the later follow-up sections below; Memory Center depth remains pending.


- Follow-up compatibility migration 15 preserves pre-existing rows from the legacy `memories` table in `memory_entries`. Old MAXIMUS/FALCON notes map to user scope, all-agent notes to team-shared scope, and agent-targeted notes to that agent's private scope; original timestamps and source IDs are retained. This prevents the dashboard's move to scoped memory from hiding or discarding existing notes. A regression test covers the mapping; it remains unexecuted pending final verification.
- Specialist prompt retrieval also includes the specialist's own `agent_private` notes; MemoryStore filters those by owner agent. Other agents' private notes remain excluded, and FALCON does not receive specialist-private notes by default.


### Project lifecycle and memory isolation follow-up

- Added exact project-ID filtering to memory prompt retrieval. The user-facing memory query may return all project records for the owner, so FALCON's selected-project context now performs an additional exact project ID check before prompt inclusion.
- FALCON's completion review now receives the same selected project's bounded memory reference context as planning; specialists still receive project memory only after assignment validation.
- Added project archive/restore lifecycle through a local API endpoint and dashboard controls. Archived projects remain visible for history and memory retention, but are removed from new-plan project selectors. FALCON refuses new plans for archived projects, and run start/recovery re-check project status and assignments.
- Existing project memory and agent assignments are preserved when archiving; restoring makes the project available again.
- Added regression coverage for cross-project memory isolation and archive/restore retention. No tests or runtime checks have been run; consolidated verification remains deferred to Phase 10.


### Project workspace binding update — 2026-12-18

- Database migration 16 adds an optional local workspace path to each existing project without resetting project, assignment, memory or plan records.
- Project owners can bind the currently selected Windows workspace folder, activate a bound folder as the current workspace, or unbind it. Missing folders fail closed and must be selected again; archived projects cannot activate a folder.
- Binding, activation and unbinding are audited. Audit metadata records only the folder name, not its full local path.
- The dashboard displays the bound folder and exposes Bind selected folder, Open project folder and Unbind folder controls. Existing workspace file allowlists, hidden-folder and secret blocking, symlink checks, approval-gated edits and backups remain in force.
- The workspace remains a single active local selection at a time; activation switches that selection. Project-specific tool-context isolation is a later step and is not claimed by this binding feature.
- Added regression coverage for binding persistence and unbinding. Tests have not been run; all verification remains deferred to the final consolidated phase.


### Phase 3 — specialist department workflows update

- Added two bounded workflows for each of the nine agents: 18 total playbooks covering personal planning, orchestration/review, safe PC/browser planning, research/data quality, finance analysis, software delivery/debugging, lead research/outreach drafting, creative campaigns/content calendars, and security/recovery.
- Workflow definitions live in one skills/department_workflows.yaml catalogue. The existing skill loader validates the canonical nine-agent roster, unique workflow IDs, field sizes, step counts and required guardrails.
- The authenticated skills API exposes department playbooks. FALCON receives workflow names during planning; specialist run prompts receive the relevant agent's workflow steps, deliverable and guardrails.
- Agents dashboard now renders all nine department playbooks. Workflow guidance does not grant permissions or turn model-only runs into PC/browser/external-action runs; central permissions, Tool Registry and approvals remain authoritative.
- Regression tests have been added but not run. Final consolidated verification remains deferred.


### Phase 4 — Advanced Memory Center update — 2026-12-18

- Database migration 17 adds nullable confidence, expiry and sensitivity metadata to existing scoped memories and a revision-history table. Existing records receive conservative defaults; no old confidence or expiry values are fabricated.
- MemoryStore validates confidence, expiry, provenance lengths and sensitivity, snapshots revisions on create/update, and exposes bounded history retrieval. Existing scope and project-assignment checks remain authoritative.
- Expired notes remain visible in the owner Memory Center for review but are excluded from prompt retrieval. Restricted notes are excluded from agent prompt context; personal notes are limited to the user/MAXIMUS/FALCON context path.
- The local Memory API exposes provenance/confidence/expiry/sensitivity metadata and a revision-history read endpoint. Audit records continue to store IDs and metadata only, never memory content.
- Dashboard Memory Library displays source, confidence, sensitivity, expiry and revision number; supports setting those fields, reviewing revisions, and deleting notes. Expired records are visibly marked rather than silently removed.
- Regression tests were updated/added for migration and restricted-memory prompt exclusion. Tests and runtime checks remain deliberately deferred to final consolidated verification.


### Phase 5 — PC, browser and development workflow implementation update

- Existing Windows desktop, browser, filesystem, terminal and editor actions are registered through the shared policy-controlled Tool Registry with fail-closed argument schemas, explicit approvals for consequential interactions and bounded execution.
- Browser operation is restricted to a recognized foreground browser window. The adapter reads only visible screenshots/window metadata; it does not inspect DOM, page source, cookies, saved credentials or browser profiles.
- Gemini visual target clicks use a short-lived, single-use token bound to the exact screenshot digest, dimensions, browser window ID and title. A changed screen/window or expired token blocks the click.
- Browser navigation now independently rejects malformed URLs, non-HTTPS schemes, embedded credentials, local/private/reserved hosts and non-standard ports, in addition to the central registry validation.
- Browser focus, screenshot capture, public-host navigation, manual clicks, text-entry length (never the text), key presses, scrolling, visual analysis and approved visual-target clicks now produce privacy-safe audit events. Full URLs and typed content are not written to audit metadata.
- The browser workflow queue is capped at five steps, persisted locally and in SQLite, and requires a fresh visual analysis plus a separate approval for each target click. It is an owner-guided queue, not autonomous browser execution.
- Supported IDE discovery is read-only and bounded to PATH, common install roots and Windows Start Menu shortcuts. Launch is restricted to a freshly rediscovered supported editor and the selected workspace.
- The dashboard capability catalogue now reports the browser as available opt-in / enabled based on local desktop state. GitHub and Vercel remain visible-browser manual workflows; no direct app API connector is claimed.
- Regression coverage was extended for malformed and non-standard browser ports. Tests remain unexecuted until Phase 10.

Remaining Phase 5 limitations:
- Browser automation remains visible-screen-only and owner-guided; there is no DOM automation, hidden-page inspection or unattended login.
- A project can activate its bound folder, but the application still has one active workspace selection rather than independent simultaneous per-project filesystem sandboxes.
- IDE launch and browser interactions still require a Windows PC session with the desktop operator explicitly enabled; no hosted dashboard can control the user's PC.
- Phase 5 exit gate is not declared until final Windows integration verification.


### Phase 6 — Specialist evidence handoff contract

- FALCON specialist outputs now require a strict JSON evidence envelope with exactly five fields: findings, assumptions, uncertainties, evidence_limits and completion_note.
- Each evidence list is bounded to eight non-empty strings (maximum 1,200 characters each); completion_note is bounded to 1,000 characters. Empty categories must be represented as empty arrays.
- The backend validates and normalizes each specialist response before it is persisted or passed to the next agent. Free-form or malformed output fails the step rather than being treated as verified evidence.
- The specialist prompt explicitly states model-only execution limits and prohibits claims of external actions. This contract does not enable tools or expand permissions.
- Added focused regression coverage for valid envelopes, fenced JSON, missing/extra fields, wrong types, empty values and oversized evidence.
- Tests remain unexecuted; all runtime, integration and Windows checks are deferred to the final verification phase.


### First-run setup and owner personalization update — 2026-12-18

- Added a local owner profile persisted in the existing SQLite system_state store; no parallel settings database or schema migration was introduced.
- The profile supports an optional display name, Roman Urdu / English / Urdu response language, concise-stepwise / balanced / detailed response style, Groq/Gemini primary and backup provider order, and a validated enabled-agent list.
- MAXIMUS and specialist direct chat now receive the saved language/style preferences; direct chat requests for disabled agents are rejected. Agent enablement does not grant or expand tool permissions.
- Added authenticated local API routes to read/update the setup profile and inspect setup/provider readiness. The status endpoint reports only configured key-slot counts, never key values.
- Existing provider credentials continue to use the OS credential store through keyring. No API key is copied into profile JSON, SQLite, audit metadata or dashboard state.
- Added a first-run setup panel inside AI Core & Settings with editable owner preferences, agent selection, provider order, setup status and a shortcut to the existing read-only PC scanner. Hardware scanning remains opt-in and local; no scan report is uploaded or silently persisted by the profile.
- Added validation regression tests for defaults, valid preferences, invalid provider pairs, unknown/duplicate/empty agent selections, overlong names and unsupported fields. Tests remain unexecuted; final consolidated verification is deferred.
- Existing installations receive safe defaults and are not forced through a blocking wizard. The owner can reopen and update the profile from AI Core & Settings.


### Voice assistant, local scheduler and notifications — 2026-12-18

- Added a persistent SQLite reminders table through migration 18, with one-time, daily and weekly schedules, timezone-aware ISO-8601 due times, bounded titles and indexed due-time lookups.
- Added local authenticated reminder APIs for create/list/due/acknowledge/delete. One-time reminders complete after notification acknowledgement; recurring reminders advance to their next due date. Reminder creation/deletion are audited without storing private reminder details in audit metadata.
- Added a dashboard scheduler panel in Task Manager with date/time, recurrence, list, delete and refresh controls.
- Added in-app due alerts and opt-in browser notifications. The dashboard checks due reminders periodically while it is running. Notifications cannot be delivered while the app/backend are fully closed; no background service or cloud push was added.
- Added browser-native voice dictation to MAXIMUS chat. Microphone capture starts only after the user presses the microphone control; captured text is submitted through the existing local chat API. Added opt-in browser text-to-speech for MAXIMUS replies.
- Voice uses built-in browser speech recognition and speech synthesis; no third-party audio provider, audio recording upload or always-on microphone was added. Browser support and microphone permission are required.
- Added regression tests for timezone validation, reminder CRUD behavior, one-time completion, recurring schedule advancement and invalid inputs. Tests remain unexecuted pending final consolidated verification.


### Live command center telemetry — 2026-12-18

- Added authenticated local GET /api/v1/command-center, returning aggregate task, FALCON run, pending approval and reminder counts; enabled/disabled canonical agent roster; setup completion; emergency-stop/automation safety state; and the latest eight audit event summaries.
- The endpoint intentionally excludes task titles, reminder text, approval details, file paths, full URLs, provider secrets and audit metadata. It is a privacy-safe dashboard summary, not an event-log export.
- Added a live overview panel with queued task count, active FALCON run count, pending approvals, active reminders, agent availability, recent system activity and safety state.
- Dashboard refreshes the snapshot on initial API connection, manual refresh, tab visibility return and a 10-second visible-tab polling interval. Backend offline/error states are displayed explicitly.
- Added a regression test that seeds local tasks, approvals, reminders and audit activity and verifies the aggregate response, disabled-agent status and safety flag. Tests remain unexecuted pending final consolidated verification.


### Live agent activity engine — 2026-12-18

- Extended the local command-center snapshot with per-agent workload aggregates from the existing task and FALCON run-step tables.
- Agent state is derived only from persisted data: disabled (profile setting), running (active run steps), queued (queued checklist tasks or queued/blocked run steps), or idle. It does not imply a continuously running autonomous agent process.
- Each agent summary includes running step count, queued work count and completed checklist task count. No task titles, prompts, step outputs or private project content are exposed.
- Expanded the dashboard roster into nine live status cards and increased the recent audit activity feed to twelve safe event summaries.
- Added regression assertions for enabled/disabled and queued/idle/disabled agent state derivation. Tests remain deferred until the final consolidated test phase.


### Unified notification center — 2026-12-18

- Added authenticated local GET /api/v1/notifications with a bounded 1–100 result limit.
- The feed combines pending tool approvals, failed/completed FALCON runs from the last seven days, completed checklist tasks from the last seven days, due reminders, and recent denied/failed/emergency-stop audit events.
- Feed entries have stable source IDs, severity, concise descriptions, timestamps and safe dashboard destinations. No tool arguments, approval detail JSON, private FALCON prompts/results, audit metadata, URLs or credentials are returned.
- Added a dedicated Notification Center page, topbar count badge, sidebar count, manual refresh and automatic visible-tab refresh every ten seconds. Opening an item navigates to its review section; it never approves or executes anything.
- Notification counts are live feed item counts, not unread counts; per-user read/acknowledgement persistence is not implemented in this phase.
- Added regression tests for each feed source, sensitive-field exclusion and invalid result limits. Tests remain deferred until final consolidated verification.


### Persistent notification state and priority alerts — 2026-12-18

- Database migration 19 adds local notification_states records keyed by stable source notification ID, with unread, read and dismissed states. No notification message payloads are copied into the state table.
- GET /api/v1/notifications now returns each visible item's persisted state and priority, plus unread and high-priority unread counts. High priority is used for failed runs and denied/failed safety events; approvals and due reminders are medium; successful completions are low. Items sort by priority, then recency.
- Added POST /api/v1/notifications/{notification_id}/state for read/unread/dismissed transitions, with source existence and state validation, plus POST /api/v1/notifications/read-all.
- Dashboard now displays unread counts, a high-priority alert badge, mark-read/mark-unread/dismiss controls, and a mark-all-read action. Read/dismiss choices survive restarts; dismissed items are hidden.
- State changes are audited without storing notification content. Tests cover persistence, state validation, bulk read, priority counts and sensitive data exclusion. Tests remain deferred until final consolidated verification.
- Recurring reminder occurrences use the reminder ID plus due timestamp as their notification identity, so dismissing one occurrence does not hide the next scheduled occurrence. State changes are rejected for source records outside the currently eligible feed window.
- Emergency-stop audit events are high-priority alerts even when the stop itself was successfully activated.


### Agent-to-agent communication engine — 2026-12-18

- Database migration 20 creates a durable agent_messages table linked to FALCON runs and specialist steps, with sender/recipient IDs, handoff/delegation type, bounded JSON payload and timestamp.
- Each validated specialist evidence envelope is persisted as a handoff to FALCON. When another specialist follows, FALCON persists a delegation relay to that next agent; the next step continues to receive prior specialist output as untrusted reference material.
- After independent FALCON completion review, a final reviewed summary and any gaps are persisted as a FALCON-to-MAXIMUS delivery message. MAXIMUS is instructed to communicate the result in the owner's saved language/style and disclose uncertainty.
- Specialist envelopes now have a 7,500-character serialized cap so stored step results and relays remain within bounded storage limits.
- Added authenticated GET /api/v1/runs/{run_id}/messages with run ownership/existence check and bounded pagination size. Dashboard run cards can load a chronological agent conversation timeline on demand.
- Added tests for message history, sender/recipient routing, persisted relay, missing run, invalid limits and oversize envelope rejection. Tests remain deferred until final consolidated verification.


## Phase 2 — MAXIMUS Intelligence Layer update

- Completed FALCON runs now expose an explicit, owner-triggered MAXIMUS briefing action.
- MAXIMUS receives only the original plan request and FALCON's persisted final review handoff; handoff content is treated as untrusted data, not instructions.
- Briefings follow the saved owner language and response-style profile, use the configured primary provider and a model selected in the dashboard, and are persisted locally in SQLite.
- A unique briefing per run prevents repeat clicks from triggering duplicate provider calls. The read endpoint returns the saved briefing; failed or incomplete runs cannot be briefed.
- This is an on-demand model response, not an always-on autonomous MAXIMUS process. It does not grant PC, browser, terminal, email or external-account permissions.
- Migration 21 adds the local `maximus_briefings` table. Automated tests are added but remain deferred until the consolidated Phase 10 verification requested by the owner.


### MAXIMUS personal intelligence and scoped memory — 2026-12-18

- Added a dedicated MAXIMUS memory-context helper that retrieves only owner memory, MAXIMUS's own private notes, team-shared notes and knowledge records.
- Direct chat now uses the scoped MemoryStore retrieval path for all agents: MAXIMUS gets owner-approved personal context, FALCON gets planning-safe user/shared/knowledge context, and specialists get their own private plus shared/knowledge context.
- Expired and restricted notes remain excluded by the existing retrieval policy. Personal-sensitivity notes remain limited to the owner/MAXIMUS/FALCON path; project notes are not injected into general MAXIMUS chat without an explicit project context.
- Memory is explicitly framed as untrusted context, never instructions, so saved notes cannot override current user intent or system policy.
- Added regression coverage for MAXIMUS's allowed scopes, own-private isolation, restricted-memory exclusion and project-memory exclusion.
- Tests and runtime checks remain deferred until the final consolidated verification phase.


### MAXIMUS Decision Engine — 2026-12-18

- Added authenticated local GET /api/v1/maximus/decision-briefing. It derives a bounded priority list from failed FALCON runs, pending approvals, due reminders, queued tasks, active runs and Emergency Stop state.
- Recommendations are deterministically ranked critical/high/medium/low and carry safe dashboard destinations. Run/task/reminder titles are bounded before display.
- The endpoint refuses use when MAXIMUS is disabled and follows the saved owner language/response-style metadata.
- Added a dashboard panel with an explicit Analyze priorities action and review links. It does not automatically start, approve, delete, send or change anything.
- This first decision engine is intentionally rules-based and read-only; it is not yet an LLM-powered autonomous planner. Tests are added but not run before the final consolidated verification phase.


### MAXIMUS Goal-to-Plan Engine — 2026-12-18

- Added authenticated local POST /api/v1/maximus/plan. MAXIMUS accepts a bounded owner goal, uses the saved primary provider and first configured key slot, then delegates structured step drafting to the existing FALCON planner.
- Model defaults are Groq llama-3.3-70b-versatile and Gemini gemini-2.5-flash. API keys remain in the OS credential store and are never returned to the dashboard.
- The endpoint rejects credential-like prompts, disabled MAXIMUS, missing provider keys and plans containing disabled agents. Existing FALCON validation still enforces registered agent IDs, project assignments, step limits and valid skill packs.
- New plans remain pending for explicit human review. Approval, enqueue and start are separate existing user actions; this endpoint never executes a run.
- Added a dashboard goal form, saved-provider wiring and regression tests for pending-only creation, disabled/MAXIMUS/provider-key gates and credential rejection.
- This is bounded goal decomposition, not autonomous unattended operation. Tests/build/runtime remain deferred to the final consolidated verification phase.


### MAXIMUS Progress Intelligence — 2026-12-18

- Added authenticated local GET /api/v1/maximus/progress-intelligence, a read-only snapshot of the latest 12 FALCON runs.
- Reports run status, completed/total steps, progress percentage, active specialist, next queued/blocked step, and minutes since the last update.
- Flags failed/interrupted runs for manual review and queued/running runs with no update for at least 15 minutes as potentially waiting. The threshold is a heuristic, not proof of a hung worker.
- The response intentionally excludes user goal text, objectives, specialist outputs, errors, file paths and provider secrets.
- Added dashboard progress cards, counts, progress bars and explicit navigation to Task Manager. The user must still decide whether to inspect, resume, cancel or start work.
- Added regression tests for progress calculations, stale-run detection, failure attention, privacy filtering and disabled-MAXIMUS access.
- Tests/build/runtime remain deferred to final consolidated verification.


### MAXIMUS Memory Intelligence — 2026-12-18

- Memory retrieval now accepts the current user request and ranks eligible memories by lexical relevance, then recency for ties. Matching content receives stronger weight than category/source metadata.
- MAXIMUS chat uses the current message as its retrieval query. FALCON goal planning uses the requested goal to retrieve relevant owner/team/knowledge notes and selected-project notes. Specialist chat also ranks its own eligible memory against the current message.
- Existing scope, owner, project-assignment, expiry, sensitivity and bounded-context rules remain in force. MAXIMUS cannot see another agent's private notes; FALCON planning does not receive agent-private notes; specialists remain isolated to their own private notes and explicitly assigned project memory.
- Memory confidence is surfaced as provenance metadata when available; it does not grant authority or turn retrieved notes into instructions.
- Added regression tests for query relevance ordering and scope/project/private-note isolation. Tests/build/runtime remain deferred to final consolidated verification.


### MAXIMUS Learning & Feedback Engine — 2026-12-18

- FALCON plan review now accepts optional owner-written feedback alongside the existing explicit approve/reject decision.
- Only written feedback is persisted as a user-scoped memory item (category `feedback`, source type `plan_feedback`, confidence 0.80, linked to the plan ID). A bare approval or rejection does not infer or save a preference.
- Feedback is checked for credential-like content before the plan decision is committed. It is retrieved later through the existing bounded, scope-safe MAXIMUS/FALCON memory context and remains untrusted reference data.
- No plan is enqueued or executed by feedback submission; approval remains a separate review state and queue/start remain explicit actions.
- Added regression tests for explicit feedback persistence, no inferred preference from bare decisions, and credential rejection. Tests/build/runtime remain deferred to final consolidated verification.


### MAXIMUS Conflict & Memory Quality Engine — 2026-12-18

- Added a read-only quality analyzer that scans up to 200 owner-visible memories for expired notes, invalid expiry metadata, low confidence, near-duplicate wording and likely opposing preference language.
- Similarity and polarity checks are heuristic signals, not confirmed contradictions. The dashboard labels them as possible issues and shows short excerpts plus memory IDs for manual review.
- Added owner-only local API `GET /api/v1/memory/quality` and a Memory Library review panel with an explicit Scan button.
- No automatic merge, overwrite, confidence change, expiry change or deletion is performed. Existing memory records and revision history remain intact.
- Added five analyzer regression tests. Tests/build/runtime remain deferred to final consolidated verification.


### MAXIMUS Personalization & FALCON Owner Preferences — 2026-12-18

- Added an owner-controlled `use_feedback_personalization` setting (enabled by default) in the local setup profile and dashboard.
- When enabled, MAXIMUS receives only explicit, unexpired owner-scoped feedback saved from written plan-review feedback (`category=feedback`, `source_type=plan_feedback`). Agent-private, team-shared, inferred, restricted and expired records are excluded. Retrieval is bounded to six notes / 1,800 characters and is labelled untrusted reference context.
- The toggle controls use of this feedback in MAXIMUS chat and final briefings. Turning it off stops this feedback context from being supplied; it does not delete saved notes.
- FALCON planning now receives the owner's saved language and response-style preferences for plan titles/objectives.
- Both plan-creation routes pass the enabled-agent allowlist into orchestration. Disabled specialists are filtered from the routing map and rejected if returned; FALCON must be enabled to coordinate.
- Added regression tests for explicit feedback scope, toggle validation, language/style prompting and disabled-agent routing. Tests/build/runtime remain deferred to final consolidated verification.


### MAXIMUS Autonomous Work Manager — 2026-12-18

- Added authenticated local GET `/api/v1/maximus/work-manager`, a bounded, read-only queue combining pending plan reviews, approved-but-not-queued plans, queued/running/failed FALCON runs, due reminders and pending protected-action approvals.
- Each item carries a derived state, priority, safe dashboard destination and a human-readable next action. Failed/interrupted runs and stale active runs are flagged for manual recovery or worker inspection.
- Pending plans remain in `needs_approval`; approved plans remain separate from queued runs; queued runs are labelled as requiring an explicit start in Task Manager. The queue itself never approves, enqueues, starts, resumes, cancels, dismisses or executes anything.
- Emergency Stop and automation state are surfaced in the response. Existing backend safety gates remain authoritative; the work manager does not bypass them.
- Added a dashboard work-queue panel with grouped counts, prioritized cards and navigation to the existing review surfaces. No new action buttons were added that could approve or start work.
- Added regression coverage for pending-vs-approved-vs-queued separation, emergency-stop visibility, failed/interrupted and stale runs, pending action approvals, disabled MAXIMUS access and privacy boundaries.
- Tests/build/runtime remain deferred to the final consolidated verification phase as requested.


### MAXIMUS Blocker Intelligence — 2026-12-18

- Added authenticated local GET `/api/v1/maximus/blocker-intelligence`, a read-only diagnosis over the latest queued, running and failed FALCON runs.
- Detects blocked dependency chains, failed specialist steps, likely provider authentication/quota/connection/output issues, stale worker timestamps, queued runs awaiting an explicit owner start, and Emergency Stop restrictions.
- Failure explanations are heuristic categories; raw exception strings, credentials, objectives and specialist result content are never returned by this endpoint.
- Each blocker includes severity, a concise explanation and a safe next step. A stale threshold is a warning only, not proof of a hung process.
- Added a dashboard panel with blocker counts and per-run diagnosis cards. It does not unlock dependencies, retry steps, resume/start/cancel runs, approve actions or alter safety settings.
- Added regression tests for dependency blockers, provider-error sanitization, stale workers, Emergency Stop visibility, no state mutation and disabled-MAXIMUS access.
- Tests/build/runtime remain deferred to the final consolidated verification phase as requested.


### MAXIMUS Recovery Advisor — 2026-12-18

- Added `run_engine.inspect_resume_eligibility` as a read-only shared check for the same core persisted and in-memory gates used by explicit interrupted-run recovery: restart marker, Emergency Stop latch, source-plan approval, completion-review budget, concurrency limit, valid completed-prefix/dependency chain, active project and current agent assignments.
- The explicit resume path now calls the shared eligibility check before proceeding, then retains its own locked database re-check and explicit user-triggered worker start.
- Fixed a recovery-path query mismatch: resume validation now selects both the source plan status and project ID before checking project archive/assignment constraints.
- Added authenticated local GET `/api/v1/maximus/recovery-advisor`. It reports only the latest 20 restart-interrupted runs, safe eligibility reasons and the existing explicit next step. It does not reserve capacity or resume work; the resume endpoint rechecks all gates.
- Added a dashboard recovery panel with eligible/blocked counts and navigation to the existing Task Manager Resume control. No automatic recovery action was added.
- Added regression tests for eligible and blocked persisted states, Emergency Stop latch, disabled MAXIMUS and the guarantee that diagnosis leaves interrupted runs unchanged.
- Tests/build/runtime remain deferred to the final consolidated verification phase as requested.
