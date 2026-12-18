# AI Army — Agent, Skill and File Ownership Map

**Purpose:** Connect the approved architecture to repository files without creating duplicate modules.

## 1. Agent definition layout

Each of the nine agent directories contains:
- `profile.yaml`: ID, display identity, role, colour/avatar reference, owner skills, default model class, memory access and permitted tool IDs.
- `instructions.md`: mission, operating procedure, task workflow, handoff rules, output contract, quality criteria and exclusions.

Agent files are configuration/documentation loaded by the existing agent catalogue. Do not create a separate Python runtime per agent.

## 2. Ownership

| Agent folder | Skill departments | Core ownership |
|---|---|---|
| `agents/maximus/` | Productivity, user context | User intent, conversation, final response |
| `agents/falcon/` | Planning and coordination | Plans, dependencies, handoff, review |
| `agents/blaze/` | PC automation | Visible desktop/browser operations |
| `agents/ares/` | Research, data analytics | Sources, evidence, data quality |
| `agents/titan/` | Trading, finance | Analysis, risk and paper simulation |
| `agents/axel/` | Coding/software | Workspace engineering |
| `agents/hunter/` | Business, e-commerce, marketing | Public leads, sales and operations |
| `agents/nolan/` | Creative/media, brand design | Creative outputs |
| `agents/orion/` | System/security | Health, permissions oversight, audit, recovery |

## 3. Skill department layout

```text
skills/
  coding/
  trading/
  finance/
  business/
  research/
  automation/
  data/
  ecommerce/
  marketing/
  creative/
  productivity/
  security/
  system/
```

Each department contains one folder per independently loadable skill, using the standard package defined in FULL_SKILL_CATALOG.md. A department folder may contain a README/index but should not contain a second skill registry if the central registry already owns it.

## 4. Core module ownership

| Existing or target path | Responsibility | Reuse/migration rule |
|---|---|---|
| `core/contracts.py` | Shared task/tool/result contracts | Extend rather than duplicate backend schemas |
| `core/agents/catalog.py` | Agent profile catalogue | Load existing agent registry |
| `core/runtime/application.py` | Composition root | One shared core instance |
| `core/runtime/manager.py` | Bounded workers and lifecycle | Preserve cancellation/shutdown |
| `core/orchestration/router.py` | Routing | Coordinate with existing planner |
| `core/permissions/policy.py` | Central allow/deny policy | Single authority |
| `core/permissions/approvals.py` | Exact, expiring, single-use approvals | Reuse current approval ticket logic |
| `core/tools/registry.py` | Tool registration and execution | All action routes migrate here |
| `core/tools/windows_adapter.py` | Existing Windows/browser/file/terminal adapters | Reuse existing backend modules |
| `core/memory/scopes.py` | Five access scopes | Keep distinct from eight categories |
| `core/memory/store.py` | Scoped memory persistence | Reconcile existing SQLite tables |
| `core/knowledge/records.py` | Knowledge contracts | Extend with source/provenance |
| `core/scheduler/engine.py` | Scheduler contract/engine | Check existing scheduler before adding |
| `core/monitoring/health.py` | Health status | Reuse existing PC scanner/resource manager |
| `core/recovery/policy.py` | Recovery rules | Connect backup implementation |
| `core/projects/context.py` | Project context contract | Reuse existing workspace manager; do not treat project selection as filesystem permission |
| `core/projects/store.py` | SQLite project registry and explicit agent assignments | Keep assignments normalized and validate against canonical agent catalogue |
| `core/memory/context.py` | Bounded, scope-filtered prompt context | Never bypass MemoryStore or project assignment checks |
| `core/voice/contracts.py` | Voice contracts | Add engines only after hardware check |

## 5. Backend adapter ownership

The existing `apps/backend/app/` remains the platform/API adapter layer. Existing modules such as `providers.py`, `database.py`, `session_security.py`, `desktop_control.py`, `browser_operator.py`, `file_editor.py`, `workspace.py`, `development_tools.py`, `pc_scanner.py`, `orchestration.py` and `run_engine.py` must be inspected and reused. Do not create second versions under new names without a migration decision.

## 6. Local-only paths

Runtime state belongs under ignored local directories such as `data/`, `memory/local/`, `logs/` and `backups/`. These are not committed. Never place API keys, tokens, cookies, personal memory databases or user project contents in Git.


## 7. Project registry and memory integration

- `core/projects/store.py` owns persistent project records and normalized agent assignments.
- `apps/backend/app/database.py` owns schema migrations 14–16 for projects, assignments, plan-project links, legacy-memory preservation and optional project workspace binding.
- `apps/backend/app/main.py` exposes authenticated local project and scoped-memory APIs.
- `apps/backend/app/orchestration.py` binds FALCON draft plans to an optional selected project and validates planned agents.
- `apps/backend/app/run_engine.py` revalidates project assignments before starting/recovering a run and before each specialist handoff.
- `core/memory/context.py` performs bounded prompt retrieval. Project-scope notes are only included for agents assigned to the selected project.
- `apps/dashboard/index.html` and `apps/dashboard/app.js` own project selection, assignment editing and scoped memory controls.
- A project can bind and activate a previously selected local workspace folder. This switches the single active workspace selection; full per-project tool-context isolation remains pending and project selection alone is not filesystem permission.


## Department workflow registry — 2026-12-18

- Added `skills/department_workflows.yaml` as the single prompt-level playbook catalogue for all nine canonical agents. Each department has two workflow templates with an ID, trigger, bounded steps, expected deliverable and explicit guardrails.
- `apps/backend/app/skill_loader.py` validates the nine-agent roster, workflow IDs, field lengths, step counts and required contract fields. The existing skill loader remains the sole access point; no parallel agent runtime was added.
- `GET /api/v1/skills` now returns validated workflow definitions, and `GET /api/v1/skills/{agent_id}` returns one agent's skill and workflow contract.
- FALCON receives workflow names in its specialist routing map. Specialist run prompts receive the assigned agent's workflow definitions and are instructed to choose the best fit. This is prompt guidance only; tool permissions still come only from central permission and Tool Registry layers.
- The Agents dashboard displays all nine departments and their workflows, including steps, deliverables and guardrails.
- Added focused regression coverage for roster completeness, workflow contract validation and API exposure. Tests have not been run; consolidated verification remains deferred until implementation is complete.


## PC, browser and development workflow ownership — 2026-12-18

- `apps/backend/app/browser_operator.py` owns recognized-foreground-browser filtering, public HTTPS navigation checks, screenshot capture and short-lived screenshot-bound visual target tokens.
- `core/tools/windows_adapter.py`, `core/tools/validation.py` and `core/tools/registry.py` remain the only agent-facing execution boundary for desktop, browser, filesystem, terminal and editor actions.
- `apps/backend/app/development_tools.py` owns bounded supported-editor discovery and fresh-scan launch resolution; `apps/backend/app/workspace.py` owns the single active selected workspace and file allowlist.
- `apps/backend/app/main.py` owns authenticated browser workflow, visible action and audit API routes. Audit metadata excludes typed text and complete navigation URLs.
- `apps/dashboard/index.html` and `apps/dashboard/app.js` own visible browser controls, visual target review, bounded five-step owner-guided queue, workflow history and capability status display.
- GitHub/Vercel browser access is manual visible UI only. Direct external service APIs are not connected by this phase.


## Specialist evidence handoff contract — 2026-12-18

- `apps/backend/app/run_engine.py` owns specialist response validation and serialization. A specialist result must contain bounded findings, assumptions, uncertainties, evidence limits and a completion note before persistence or downstream handoff.
- `apps/backend/tests/test_specialist_handoff.py` covers the response contract and malformed-output rejection. The suite is intentionally deferred until consolidated testing.
- This evidence contract is for model-only reasoning. It does not grant a specialist browser, PC, terminal, messaging, payment or external API access.


### First-run setup and owner profile ownership

- apps/backend/app/setup_profile.py owns validation and persistence for the single local owner profile, using the existing system_state table. It does not store provider secrets.
- apps/backend/app/main.py exposes the authenticated /api/v1/setup/profile and /api/v1/setup/status routes, applies saved language/style preferences to direct agent chat, and rejects chat requests for owner-disabled agents.
- apps/dashboard/index.html, app.js and styles.css own the first-run setup panel and profile controls inside AI Core & Settings.
- Provider API keys remain owned by apps/backend/app/providers.py and the OS keyring credential store; the setup profile only stores provider priority.
- apps/backend/tests/test_setup_profile.py owns focused profile validation regression coverage. Tests are intentionally not run before final consolidated verification.


### Voice and scheduler ownership

- apps/backend/app/reminders.py owns timezone validation and local SQLite reminder lifecycle logic.
- apps/backend/app/database.py migration 18 owns the reminders table and due/status index.
- apps/backend/app/main.py exposes authenticated reminder create/list/due/notification-acknowledgement/delete endpoints.
- apps/dashboard/index.html, app.js and styles.css own the reminder panel, in-app/browser notification polling, explicit-click voice dictation and opt-in text-to-speech.
- apps/backend/tests/test_reminders.py owns reminder validation and scheduling regression coverage. Tests are not run before the final verification stage.


### Live command center ownership

- apps/backend/app/main.py owns the authenticated /api/v1/command-center aggregate endpoint. It returns counts and safe activity metadata only; it does not expose private task/reminder/approval content or audit metadata.
- apps/dashboard/index.html, app.js and styles.css own the overview telemetry panel, agent availability roster, recent event feed, polling and explicit refresh control.
- apps/backend/tests/test_command_center.py owns the command center aggregation regression test. Tests are deferred to the final verification phase.


### Live agent activity engine ownership

- apps/backend/app/main.py derives each canonical agent's enabled/disabled, running, queued or idle state from setup profile, tasks and active FALCON run steps. The API returns counts only, not task/step content.
- apps/dashboard/app.js renders the live agent roster and updates it with the command-center snapshot; apps/dashboard/styles.css owns status-card presentation.
- apps/backend/tests/test_command_center.py covers agent status aggregation from persisted records.


### Unified notification center ownership

- apps/backend/app/main.py owns GET /api/v1/notifications. It composes safe summaries from local approvals, FALCON runs, completed tasks, due reminders and security audit events.
- apps/dashboard/index.html owns the notification navigation entry, topbar/sidebar counters and dedicated notification page; apps/dashboard/app.js owns feed rendering, refresh, count badges and safe navigation; apps/dashboard/styles.css owns severity and responsive presentation.
- apps/backend/tests/test_notifications.py covers source aggregation, private payload exclusion and limit validation. Notifications are live feed items, not read/unread records.


### Persistent notification state ownership

- apps/backend/app/database.py migration 19 creates notification_states, storing only stable notification IDs, state and update time.
- apps/backend/app/main.py owns notification state transitions and bulk read APIs; list_notifications joins saved state and derives unread/high-priority counts.
- apps/dashboard/index.html, app.js and styles.css provide unread/high-priority badges, per-item read/unread/dismiss controls and mark-all-read.
- apps/backend/tests/test_notifications.py covers feed privacy, state persistence, priority and bulk-read behavior. Tests are intentionally not run until final consolidated verification.
- Reminder notification IDs include the due timestamp so each recurrence can independently become unread; state updates validate that the source remains eligible for the current feed.
- Emergency-stop audit events are high-priority alerts even when the stop itself was successfully activated.


### Agent-to-agent communication ownership

- apps/backend/app/database.py migration 20 owns durable agent_messages storage.
- apps/backend/app/run_engine.py validates and persists specialist-to-FALCON handoffs, FALCON-to-next-agent relays, and FALCON's reviewed final delivery to MAXIMUS.
- apps/backend/app/main.py exposes GET /api/v1/runs/{run_id}/messages for the authenticated local dashboard.
- apps/dashboard/app.js and styles.css render an on-demand chronological conversation timeline in each FALCON run card.
- apps/backend/tests/test_agent_messages.py covers message persistence, routing, API validation and bounded payloads. Tests are deferred until final consolidated verification.


### MAXIMUS personal intelligence and memory ownership

- `core/memory/context.py` owns bounded MAXIMUS retrieval across owner, MAXIMUS-private, team-shared and knowledge scopes. Restricted, expired, other-agent-private and unselected-project notes are excluded.
- `apps/backend/app/main.py` routes direct chat through scope-specific retrieval: MAXIMUS owner context, FALCON planning context, and specialist-private/shared/knowledge context.
- Retrieved memory is explicitly treated as untrusted context, never executable or policy instructions.
- `apps/backend/tests/test_memory_context.py` covers MAXIMUS scope boundaries and isolation; tests remain deferred until final consolidated verification.


### MAXIMUS Decision Engine ownership

- `apps/backend/app/main.py` owns GET `/api/v1/maximus/decision-briefing`, a read-only priority analysis over local task, run, approval, reminder and safety state.
- `apps/dashboard/index.html`, `app.js` and `styles.css` own the explicit Analyze priorities panel and safe navigation to human review pages.
- `apps/backend/tests/test_maximus_decisions.py` covers clear-state output, fail-safe Emergency Stop priority and disabled-MAXIMUS rejection. Tests remain deferred to final consolidated verification.


### MAXIMUS Goal-to-Plan Engine ownership

- `apps/backend/app/schemas.py` defines `MaximusPlanCreate`, a bounded owner goal and optional project ID.
- `apps/backend/app/main.py` owns POST `/api/v1/maximus/plan`; it selects the saved primary provider and configured key slot, delegates to the existing validated FALCON planner, and persists a pending plan.
- `apps/dashboard/index.html`, `app.js` and `styles.css` own the MAXIMUS goal form. The resulting plan appears in Task Manager for explicit approval.
- `apps/backend/tests/test_maximus_planning.py` covers pending-only plan creation, disabled-agent/provider-key gates and credential-like prompt rejection. Tests remain deferred to final consolidated verification.


### MAXIMUS Progress Intelligence ownership

- `apps/backend/app/main.py` owns GET `/api/v1/maximus/progress-intelligence`; it reads only run/step status metadata and omits prompts, objectives, outputs and errors.
- `apps/dashboard/index.html`, `app.js` and `styles.css` own the FALCON Run Health panel, progress cards and manual Task Manager navigation.
- `apps/backend/tests/test_maximus_progress.py` covers progress aggregation, stale/failed attention, privacy filtering and disabled-MAXIMUS access. Tests are deferred to final verification.


### MAXIMUS Memory Intelligence ownership

- `core/memory/context.py` owns token-based relevance ranking, recency tie-breaking, confidence provenance labels and bounded scope-safe context formatting.
- `apps/backend/app/orchestration.py` supplies the current planning goal to owner/team/knowledge and selected-project memory retrieval.
- `apps/backend/app/main.py` supplies the current user message to MAXIMUS and specialist memory retrieval.
- `apps/backend/tests/test_memory_relevance.py` covers relevant-first retrieval and confirms private/project scope isolation. Tests are deferred to final verification.


### MAXIMUS Learning & Feedback ownership

- `apps/backend/app/schemas.py` adds a bounded optional feedback field to plan decisions.
- `apps/backend/app/main.py` validates and persists explicit owner-written feedback as scoped user memory after a plan decision.
- `apps/dashboard/app.js` presents an optional feedback field on pending FALCON plans and submits it with the user's approve/reject choice.
- `apps/backend/tests/test_maximus_feedback.py` covers persistence, no inferred preference, and secret rejection. Tests remain deferred to final verification.


### MAXIMUS Memory Quality ownership

- `core/memory/quality.py` implements bounded read-only quality flags for expired, invalid-expiry, low-confidence, near-duplicate and possible-conflict records.
- `apps/backend/app/main.py` exposes the owner-only `/api/v1/memory/quality` scan and privacy-safe audit metadata.
- `apps/dashboard/index.html`, `app.js`, and `styles.css` provide the explicit Memory Library scan and manual-review results.
- `apps/backend/tests/test_memory_quality.py` covers flags, heuristic conflict detection, unrelated notes, bounds and no mutation. Tests remain deferred to final verification.


### MAXIMUS Personalization ownership

- `apps/backend/app/setup_profile.py` validates the owner-controlled `use_feedback_personalization` preference.
- `core/memory/context.py` exposes only explicit, unexpired, owner-scoped plan feedback to MAXIMUS, with bounded retrieval and scope/sensitivity filters.
- `apps/backend/app/main.py` supplies feedback context to MAXIMUS chat and final briefings only when the owner toggle is enabled; both FALCON plan routes pass the enabled-agent allowlist.
- `apps/backend/app/orchestration.py` applies owner language/style preferences to plan presentation and filters disabled specialists before provider planning.
- `apps/dashboard/index.html`, `app.js`, and `styles.css` expose the feedback-personalization control in the setup wizard.
- Tests: `apps/backend/tests/test_maximus_personalization.py`, `test_setup_profile.py`, and `test_orchestration.py`. Tests remain deferred to final verification.
