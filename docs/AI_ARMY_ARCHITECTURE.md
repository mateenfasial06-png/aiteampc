# AI Army — Final Architecture and Full-Control Capability Map

**Architecture status:** Product structure and core boundaries are established. This document describes the target architecture; modules are migrated and wired in stages. A folder or capability declaration does not mean the capability is already operational.

## Product shape

AI Army is a local-first Windows desktop operator with a quiet MAXIMUS home, a full agent workspace, nine specialist role profiles, a shared task runtime and a single permission boundary. It runs locally on the user's PC. The dashboard/API bind to loopback only. Groq/Gemini are optional model providers; no GitHub, Vercel, Gmail, WhatsApp, LinkedIn or other app-specific API connectors are part of the product. Websites are operated through the user's visible signed-in browser session.

## Final repository layout

```text
aiteampc/
├── main.py                         # One-command Windows bootstrap/launcher
├── requirements.txt                # One minimal pinned runtime dependency list
├── README.md
├── AI_ARMY_MASTER_REQUIREMENTS.md
├── .env.example
├── .gitignore
├── config/
│   ├── master_config.example.yaml  # App, runtime, storage and privacy defaults
│   ├── agent_registry.yaml         # Exactly nine agents and visual identities
│   ├── permissions.yaml            # Agent allow/deny profiles and approval policy
│   ├── task_router.yaml            # Specialist routing, budgets and handoff limits
│   ├── tool_catalog.yaml           # Declared local/browser capabilities and risk
│   └── scheduler.yaml              # Disabled-by-default schedules
├── agents/                         # Nine role workspaces/persona documentation
│   ├── maximus/ falcon/ blaze/
│   ├── ares/ titan/ axel/
│   └── hunter/ nolan/ orion/
├── core/                           # Shared product engine (no UI/API dependency)
│   ├── agents/                     # Agent catalogue and profile loading
│   ├── runtime/                    # Lifecycle, bounded workers, composition root
│   ├── orchestration/              # FALCON plan, dispatch, handoff and review
│   ├── permissions/                # Central policy and single-use approval tickets
│   ├── tools/                      # Registered tools and platform adapters
│   ├── memory/                     # Five scoped memory domains
│   ├── events/                     # In-process events; durable audit in SQLite
│   ├── knowledge/                  # Source-aware knowledge library
│   ├── scheduler/                  # Internal schedules and recurring jobs
│   ├── monitoring/                 # Hardware, health, resource and task status
│   ├── recovery/                   # Backups, restart recovery and safe restore
│   ├── voice/                      # Explicit STT/TTS and interruption
│   └── projects/                   # Workspace and project context
├── apps/
│   ├── backend/app/                # FastAPI, SQLite, Windows/browser/provider adapters
│   └── dashboard/                  # MAXIMUS home, agent workspace and controls
├── scripts/                        # Setup, diagnostics and maintenance
├── data/                           # Generated local-only state; never committed
├── memory/local/                   # Local memory data; never committed
├── logs/                           # Local operational logs; never committed
├── backups/                        # Local backup snapshots; never committed
├── skills/                         # Agent skill definitions and loader
├── scripts/                        # Setup, diagnostics and maintenance scripts
├── docs/                           # Architecture, setup, safety and operator guide
└── apps/backend/tests/              # Consolidated backend tests
```

The existing `apps/backend/app` modules are retained as working adapters during migration. Do not duplicate them just to satisfy the tree. `core/` becomes the shared engine; backend routes should become thin authenticated request/response adapters.

## Nine agents

1. **MAXIMUS** — main assistant, conversation, personal context and task intake.
2. **FALCON** — chief coordinator, planning, assignment, dependencies, review and reporting.
3. **BLAZE** — visible desktop/browser operator.
4. **ARES** — web research, source verification and evidence.
5. **TITAN** — finance analysis, risk calculations and watchlists; no transactions.
6. **AXEL** — universal coding operator across detected editors/IDEs, workspace files, terminal and Git.
7. **HUNTER** — public lead research, verification, deduplication and outreach drafts.
8. **NOLAN** — design, creative content, branding and media workflows.
9. **ORION** — system health, permission enforcement, audit and safe recovery.

Agent cards are identities, not nine heavyweight models or always-on processes. A single resource-aware runtime schedules role-specific model calls and tools.

## Full-control capability domains

- **Perception:** full-screen capture, foreground window/title, multi-monitor metadata and optional screenshot vision; no credential/cookie/OTP extraction.
- **Desktop:** window discovery/focus, mouse, keyboard, hotkeys, scrolling and visible application switching.
- **Browser:** supported visible browsers, current screenshot, public HTTPS navigation, visual target suggestions, target freshness/window binding, user-approved clicks and safe text entry. Sending, publishing, purchasing, account changes and form submission remain separately approved.
- **Applications and IDEs:** discover installed editors/IDEs, open a selected project, switch applications and use their visible UI. Support is adapter-based; unknown/portable applications may need manual selection.
- **Coding:** workspace inventory, safe file read, proposed diffs, approval, backups, restore proposals, bounded terminal commands, Git workflows, build/test/debug loops.
- **System:** read-only Windows/CPU/RAM/GPU/VRAM/disk/audio/display inventory; resource monitor; process/window awareness; no silent software installs, drivers, admin actions, overclock or security setting changes.
- **Research:** public web research and source-backed summaries; no private account API connectors.
- **Voice:** explicit microphone activation, visible/correctable transcript, interruptible TTS, installed voice discovery and text fallback.
- **Memory/knowledge:** user, agent-private, team-shared, project and source-aware knowledge scopes.
- **Operations:** task queue, bounded retries/timeouts, schedules, reports, audit, backup, restart recovery and emergency stop.

## Universal execution pipeline

`User request → MAXIMUS intent → FALCON plan → policy check → user approval if required → tool registry → platform adapter → bounded result → audit/event store → FALCON review → MAXIMUS response`

Models never call operating-system APIs directly. Every action is represented as a typed request. Each adapter validates its own arguments and context even after the central policy check.

## Approval and safety boundaries

- Autonomous by default only for read-only research, planning, summaries, drafting, internal tasks and approved-workspace code work.
- Ask before file overwrites, deletes, external messages, public posts, form submission, purchases, account/security changes, software installation, administrator actions or financial operations.
- Deny password/OTP/cookie/private-key extraction, security prompt bypass, malware, stealth, and autonomous financial transactions.
- Emergency Stop blocks new work, cancels queued work and requests cooperative cancellation of active work. Explain when an OS/provider call cannot be interrupted instantly.
- Never claim an action succeeded until its adapter confirms the result.

## Hardware and model policy

Run a read-only PC scan before selecting local models or speech engines. Target hardware is Windows 10, 8 GB RAM and 50 GB+ free storage, but CPU/GPU/VRAM are not yet verified. Prefer one shared lightweight model, one concurrent model task by default, and Groq/Gemini fallback where configured. Do not run nine models. Never install a model/runtime or change Windows settings without approval.

## Implementation order for the compressed build window

1. Freeze this folder map, contracts, configuration and security boundaries.
2. Complete shared-core runtime, agent catalogue, policy, tool registry and event contracts.
3. Wire existing backend desktop/browser/file/terminal/provider modules through the shared policy and registry.
4. Complete MAXIMUS/FALCON handoff, scoped memory, project context and skill loading.
5. Add application/IDE operation, system monitoring, voice and scheduler adapters.
6. Finish the dashboard shell and connect every panel to real backend state.
7. Only after the feature set is in place, run one consolidated Windows test, security, clean-install and real-PC verification pass.

## Current implementation caveat

The repository already has a working API/dashboard foundation, local SQLite, provider chat, nine role profiles, FALCON model-only runs, approved workspace edits, restricted terminal execution, Windows desktop controls, visible browser controls and Gemini screenshot suggestions. The shared-core package, configuration domains, tool registry, Windows/browser/file/terminal adapters, short-lived one-use approval tickets and backend lifecycle composition root have now been added. Existing API endpoints are still being migrated to call the shared registry consistently; voice engines, full scheduler execution, complete first-run wizard and native packaging remain unfinished. This architecture is not a release-completion claim.


## Approved specification set (2026-12-16)

The user has approved the architecture with **all skill departments**, **research + paper trading**, **local-first memory**, and **no corrections**. This freezes the target design, not implementation status.

Read the detailed specifications in this order:
1. [Approved Master Specification](APPROVED_MASTER_SPECIFICATION.md) — canonical product contract and system diagram.
2. [Full Skill Catalogue](FULL_SKILL_CATALOG.md) — complete department and individual-skill inventory.
3. [Memory Specification](MEMORY_SPECIFICATION.md) — eight memory categories, five access scopes, schema, retention and privacy.
4. [Agent Permissions](AGENT_PERMISSIONS.md) — authority, risk classes, approvals and prohibited actions.
5. [Model Strategy](MODEL_STRATEGY.md) — Groq/Gemini/local routing and resource policy.
6. [Agent and Skill File Map](AGENT_AND_SKILL_FILE_MAP.md) — ownership and repository mapping.
7. [Implementation Roadmap](IMPLEMENTATION_ROADMAP.md) — phased development and release gates.

**Approved decisions:** all major skill departments; TITAN research + paper trading only; local-first SQLite memory; one shared resource-aware runtime; Groq preferred hosted primary and Gemini secondary; local model only after actual hardware scan. The eight memory categories are classified within five access scopes; they are not eight separate permission scopes.

No implementation work is represented as completed by these documents. Before coding, reconcile every planned file against the current repository and reuse existing backend/core modules instead of duplicating them.
