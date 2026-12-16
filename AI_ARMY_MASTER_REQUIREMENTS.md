# AI Army — Master Requirements

**Repository:** mateenfasial06-png/aiteampc  
**Status:** Active build; local foundation implemented, full autonomous product still in progress. See [Full Project Audit](docs/FULL_PROJECT_AUDIT.md) for verified status and release checklist.  
**Primary target:** Windows 10 desktop PC  
**Design direction:** Hybrid Dark command center with clean, readable panels.

## 1. Vision

Build a personal AI operating system with nine coordinated male assistant personas, a central command dashboard, shared and private memory, task routing, persistent dependency-aware task queue, approved PC/browser operations, voice interaction, visible browser workflows, scheduling, reporting, monitoring, and safe automation.

The system must be practical, modular, hardware-aware, free-first where feasible, and honest about external service limits and costs.

## 2. The nine assistants

1. **MAXIMUS — Personal Assistant:** Main user-facing assistant; personal planning, reminders, memory, task intake, business and earning-opportunity research, and handoffs.
2. **FALCON — Chief Commander:** Breaks work into tasks, assigns agents, manages priorities and schedules, verifies results, resolves conflicts, and produces status reports.
3. **BLAZE — PC Operator:** Performs permitted browser, desktop, application, and file operations within approved workspaces and permission boundaries.
4. **ARES — Research Analyst:** Web research, source checking, market and competitor research, and evidence-based reports.
5. **TITAN — Finance Analyst:** Financial education and analysis, watchlists, risk calculations, portfolio tracking, and journals. Analysis only; no autonomous trades, transfers, or handling of financial credentials.
6. **AXEL — Software Engineer:** Coding, websites, applications, APIs, debugging, tests, and Git workflows.
7. **HUNTER — Business Development:** Lead research and verification, proposals, outreach drafts, CRM preparation, and business development for Dain AI Solutions. External outreach requires user approval.
8. **NOLAN — Creative Director:** Branding, design direction, content, SEO, social campaigns, video concepts, and creative assets.
9. **ORION — System & Security Manager:** Local system health, permission enforcement, security monitoring, audit review, emergency-stop oversight, and safe recovery guidance.

All nine assistants should have male identities/personas and male-sounding voices where a suitable voice is available. Each should have its own avatar, accent colour, workspace, skills, task history, and agent memory.

## 3. Dashboard and user experience

Create a desktop-first responsive dashboard with a premium Hybrid Dark appearance, clean panels, restrained neon blue/cyan/purple accents, smooth but lightweight animations, and clear status indicators.

Core areas:
- Command Center and direct assistant chat
- Agent Army status cards and individual workspaces
- Task inbox, task details, and agent-to-agent handoffs
- Project manager and project workspaces
- Local task inbox and user-approved browser workflow queue
- Knowledge and Skills Library
- Scheduler and automation controls
- Performance monitor and daily reports
- Local workflows and browser-session status (no external app API connectors)
- System health, security center, approvals, and emergency stop
- Voice input/output controls and notifications

Do not make the interface visually noisy. Keep it usable on the user's desktop and readable on mobile. Mobile remote control of the PC is not a requirement.

## 4. Hardware and model strategy

Known target hardware:
- Windows 10
- 8 GB RAM
- More than 50 GB free storage
- Internet available
- CPU and GPU/VRAM not yet verified

Before choosing or installing a model/runtime, run a hardware audit: Windows build, CPU model and cores, RAM, GPU and VRAM, free disk space, and relevant virtualization/runtime support.

Do not run nine separate heavyweight models. Prefer one lightweight quantized local model shared by agent profiles, with a task queue, strict concurrency limits, and memory-aware operation. Compare local and hosted options by actual compatibility, cost, privacy, and performance. No model or runtime is final until the hardware audit and current compatibility/security checks are complete.

The local system can perform background work only while the PC is powered on, awake, and connected to the internet.

## 5. Memory and knowledge

Implement separated memory scopes:
- User/personal memory
- Agent-private memory
- Shared team memory
- Project memory
- Knowledge and skills library

Use access controls so agents only read/write memory needed for their role. Store sources, timestamps, and version information for knowledge items. Provide user review and correction controls.

## 6. Agent communication and task routing

Use structured task records containing:
- Task ID
- Sender and receiver
- Objective and context
- Constraints and expected output
- Priority and deadline, when applicable
- Status and timestamps
- Result, evidence, and verification state

FALCON coordinates task assignment and review. Prevent infinite agent loops, duplicate work, runaway retries, and unbounded tool use with budgets, timeouts, queue limits, and explicit completion states.

Current implementation boundary: approved plans are explicitly enqueued and separately started by the user. The first execution worker is model-only: specialist steps call the selected Groq/Gemini provider sequentially, receive the previous step's result, and persist status/results. A failed provider call is retried once. Workers cannot use PC, browser, terminal, email, messaging, publishing, account or payment tools. Cancellation and Emergency Stop persist cancellation; an in-flight provider HTTP request cannot be forcibly interrupted and its late result is discarded. Backend restart marks an interrupted run failed rather than silently resuming it. Tool-capable execution remains gated behind future permission and approval work.

## 7. Permissions and autonomy

Autonomous within approved scope:
- Research, planning, summarization, and drafting
- Coding and tests inside the designated development workspace
- Reversible file operations inside approved workspaces
- Scheduling and internal reports

Require explicit user approval before:
- Sending email, WhatsApp, LinkedIn, or other external messages
- Publishing content or making public posts
- Installing software or changing system/security settings
- Deleting important files or overwriting files outside approved workspaces
- Changing credentials, API secrets, or account permissions
- Purchases, payments, transfers, or live financial trades

Never request passwords, OTPs, private keys, or raw account credentials in chat. Use user-controlled OAuth or secure local secret storage. Provide a global emergency stop and audit log.

## 8. Integrations

Product decision: do not build external app API connectors or ask for GitHub, Vercel, Gmail, WhatsApp, HubSpot, LinkedIn or other app API tokens. Where website work is needed, use the user's visible, signed-in browser session and explicit approval. Groq/Gemini model-provider keys are separate and may be configured locally for AI inference.

For every browser workflow, verify the visible website origin, current signed-in state, requested action and exact target before acting. Never extract passwords, OTPs, cookies or private keys. Require approval before sending, publishing, account/security changes or other protected actions.

## 9. Universal inbox and business workflows

Where supported and authorized, collect incoming messages, website enquiries, email threads, and CRM notifications into a unified task inbox. MAXIMUS classifies and FALCON routes items to the appropriate agent. Agents may prepare suggested replies; sending requires approval.

HUNTER should support legitimate public business lead research, deduplication, source tracking, and verified contact details. Respect applicable laws, privacy rules, and platform terms.

## 10. Voice

Evaluate local speech-to-text and text-to-speech options after hardware audit. Provide speech input, spoken responses, agent-to-agent voice notifications where practical, and selectable male-sounding voices where available. Voice must not default to a female voice when a suitable male option exists. Keep text controls available as fallback.

## 11. Monitoring, quality, and recovery

Provide:
- System health and resource monitoring
- Task success/failure and duration tracking
- Agent activity and error logs
- Automated tests for core workflows
- Safe recovery for reversible failures
- Backups and restore guidance
- Clear reports when an issue cannot be repaired automatically

Never claim quality or performance improvements without measured test results. Self-repair must not bypass approval boundaries or make risky system/security changes.

## 12. Final repository structure

The canonical folder map is maintained in [AI Army Architecture](docs/AI_ARMY_ARCHITECTURE.md). The repository is organized around these boundaries:

- `main.py`: one-command Windows bootstrap and launcher.
- `config/`: agent registry, permissions, task routing, tool capability catalogue, runtime and scheduler defaults.
- `agents/`: nine specialist identity/workspace descriptions.
- `core/`: shared runtime, orchestration, agent catalogue, permissions, tool registry, memory scopes, events, knowledge, scheduler, monitoring, recovery, voice and project context.
- `apps/backend/app/`: authenticated local API, SQLite persistence and Windows/browser/provider adapters. It remains compatible while services migrate into `core/`.
- `apps/dashboard/`: MAXIMUS home, agent workspace, task/approval/project/system panels and voice controls.
- `skills/`: bounded reusable skills loaded for specialist roles.
- `data/`, `memory/local/`, `logs/`, `backups/`: generated local-only state; never commit personal data or secrets.
- `scripts/`: setup, diagnostics and maintenance.
- `docs/`: product blueprint, architecture, safety, setup and operator documentation.
- Existing backend tests remain under `apps/backend/tests/`; consolidate and run them after the feature-complete build.

No external app API connector layer is required or permitted in this product direction. Website interactions use the user's visible signed-in browser session.

## 12A. Core execution contract

All model-generated actions are proposals, never direct OS commands. A request must pass the registered tool/action catalogue, the requesting agent's allowlist, global Emergency Stop, argument validation, workspace/browser context validation, and explicit user approval when required. Only then may a platform adapter execute it. Results are bounded, persisted and audited. Unknown actions fail closed.

The nine agent profiles share one resource-aware runtime; do not launch nine heavyweight models. Local model/runtime selection waits for a real hardware scan. External messages, public publishing, form submission, purchases, account/security changes, software installation and financial operations require separate explicit approval. Password, OTP, cookie and private-key extraction and security-prompt bypass are always denied.

## 13. Implementation phases

1. Verify repository access and commit this requirements baseline.
2. Audit PC hardware and Windows compatibility.
3. Select model/runtime and establish secure local development environment.
4. Create repository skeleton, configuration, logging, and tests.
5. Build the dashboard shell and agent registry.
6. Implement task queue, FALCON orchestration, approvals, and emergency stop.
7. Implement MAXIMUS and then the remaining agent profiles and workspaces.
8. Add scoped memory and knowledge library.
9. Add PC tools and visible browser workflows with permission checks; do not add external app API connectors unless the user explicitly changes this decision.
10. Add voice, scheduler, reports, monitoring, backups, and recovery.
11. Run security, functionality, and performance tests; document Windows setup.

## 14. Acceptance criteria

The project is not considered complete until:
- The application launches reliably on the verified Windows PC.
- All nine agents appear with their approved names and role boundaries.
- Tasks can be assigned, tracked, handed off, and reviewed.
- Memory scopes and permissions are enforced.
- Approval gates block protected external or destructive actions.
- Emergency stop halts automation.
- Integrations clearly show connected, unavailable, and permission-limited states.
- Logs, tests, backups, and setup instructions are present.
- Resource use is measured and appropriate for the actual hardware.

## 15. Confirmed decisions and open items

Confirmed:
- Nine male assistant identities and roles listed above.
- Hybrid Dark dashboard with clean panels.
- Windows 10 target, 8 GB RAM, 50 GB+ free storage, internet available.
- Free-first and hardware-aware design.
- No mobile remote control requirement.
- Safe autonomy with approvals for external and high-impact actions.

Still to verify or decide:
- Exact CPU, GPU, VRAM, and Windows build.
- Final local model and runtime.
- Exact dashboard framework and backend.
- Which websites should be supported through visible browser UI and what approval boundaries apply; do not add external app API connectors.
- Final voice engine and available male voices.
- Detailed autonomy and approval preferences.

This document is a requirements baseline, not a claim that the software has already been implemented.


## 16. Implementation status snapshot — 2026-12-16

This section records implementation progress without changing the product requirements above.

**Implemented foundation:** Windows launcher and local FastAPI dashboard; nine agent role profiles; Groq/Gemini multi-turn chat with SQLite conversation history and OS-keyring key storage; SQLite migrations and audit events; per-launch local session token; read-only PC inventory; opt-in desktop controls with visible-window switching and safe public HTTPS browser launch; FALCON draft-plan generation, saved review and approve/reject; persistent selected workspace; AXEL file-edit proposals with unified diff, explicit approval, backup and proposal-based restore; restricted terminal command proposals with exact approval, selected-workspace execution, timeout/output limits and Emergency Stop cancellation.

**Universal coding workflow:** IDE discovery checks PATH, common Windows install roots and Start Menu shortcuts. The selected workspace can be passed to supported editors. Portable/custom installs and editor-specific behavior still require validation on the target PC.

**Verification:** The latest completed passing CI run at this snapshot is Run #284: 81 Windows backend tests passed, dashboard JavaScript syntax passed, and the Python launcher compile and dependency installation checks passed. Verified coverage includes MAXIMUS multi-turn conversation history, FALCON draft planning, safe browser opening and visible-window app switching. CI does not replace a real Windows PC test.

**Not yet complete:** MAXIMUS voice and task intake, FALCON task execution/queue/retries, independent agent workers, central permission enforcement for every tool, visual browser reasoning and interaction (only user-initiated public HTTPS URL opening is implemented), voice, scheduler, first-run wizard, native desktop shell, installer, full backup/recovery and real-device validation. Agent cards remain role profiles, not nine autonomous workers.

**Confirmed integration boundary:** Do not add external app API connectors or app-specific API tokens for GitHub, Vercel, Gmail, WhatsApp or similar services. Website tasks are intended to use the user's visible, signed-in browser session with explicit approval. Groq and Gemini remain model-provider APIs, not external app integrations.

The software remains **not release-ready**. Do not create the final ZIP until the release acceptance criteria in this document and the technical audit are verified.


## 17. Shared-core architecture implementation — 2026-12-16

The canonical folder map is frozen in `docs/AI_ARMY_ARCHITECTURE.md`. The repository now includes shared contracts, the nine-agent catalogue with persona/voice/skill metadata, bounded runtime, core composition root, FALCON routing configuration, fail-closed permission policy, one-time request-bound approval tickets, registered Windows desktop/browser/IDE/workspace/file/terminal/hardware/resource/process adapters, scoped memory storage and API, internal event bus, knowledge records, scheduler contracts, monitoring snapshot and restart-recovery policy. The backend initializes the shared core during application startup and exposes a core capability status endpoint.

SQLite schema is now version 10, including persistent browser workflow events and five-scope memory entries. Browser queue and execution history remain distinct from automatic execution: every browser action still requires fresh analysis and separate approval.

**Important boundary:** The shared registry and adapters are established, but all existing API endpoints have not yet been migrated through the registry and central policy. Voice engines, full scheduler execution, complete first-run wizard, native desktop packaging, and end-to-end autonomous tool orchestration remain to be implemented. No test or actual-PC verification is claimed for this architecture batch. Do not prepare the release ZIP until the consolidated verification phase is completed.


## 18. Approved master specification

The user approved the full architecture on 2026-12-16 with these final decisions:
- Skill scope: all major professional skill departments.
- Trading: research and paper trading only; no live financial transactions.
- Memory: local-first.
- Architecture: approved without corrections.

The canonical specification set is maintained in [Approved Master Specification](docs/APPROVED_MASTER_SPECIFICATION.md), with detailed documents for the [Full Skill Catalogue](docs/FULL_SKILL_CATALOG.md), [Memory Specification](docs/MEMORY_SPECIFICATION.md), [Agent Permissions](docs/AGENT_PERMISSIONS.md), [Model Strategy](docs/MODEL_STRATEGY.md), [Agent and Skill File Map](docs/AGENT_AND_SKILL_FILE_MAP.md), and [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md).

The eight memory categories are separate from the five access scopes. SQLite remains the initial local source of truth. Groq is the preferred hosted primary, Gemini is supported secondary, and any local model is selected only after a read-only hardware scan. The nine agents share a resource-aware runtime; they are not nine separate heavyweight models.

These documents freeze the approved target architecture only. Existing and planned capability status must remain distinct; no implementation, testing or Windows PC verification is claimed by this specification update.
