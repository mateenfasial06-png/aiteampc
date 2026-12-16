# AI Army — Approved Master Specification

**Status:** APPROVED / ARCHITECTURE FROZEN  
**Product:** AI Army — local-first personal AI operating system  
**Repository:** `mateenfasial06-png/aiteampc`  
**Target:** Windows 10; initial planning target 8 GB RAM and 50 GB+ free disk. CPU, GPU and VRAM remain unverified until a read-only scan.

## 1. Approval record

The user explicitly approved this specification with these decisions:

| Decision | Approved |
|---|---|
| Skill scope | All major professional departments |
| Trading | Research and paper trading; no live financial actions |
| Memory | Local-first |
| Architecture | Approved |
| Corrections | None |

This document freezes product architecture and requirements. It does not claim that planned capabilities are implemented. Development begins only after this specification set is published and reconciled with the current repository.

## 2. Product principles

1. Local-first: dashboard, API, SQLite data, project state and memory remain on the user's PC.
2. Free-first: use free/local options where feasible; disclose external provider limits, quotas and costs.
3. One shared runtime: nine specialist personas do not mean nine heavyweight models or nine always-running processes.
4. Visible operation: PC and browser operations must be visible, scoped and auditable.
5. Least privilege: each agent receives only the skills, memory and tools required for its assigned task.
6. Approval before consequential action: sending, publishing, purchases, financial transactions, destructive changes, installs and security/account changes require explicit approval.
7. Evidence before claims: report only actions and checks confirmed by tool results.
8. Modular extensibility: skills and agent instructions can be added or updated without redesigning the core.
9. Hardware-aware operation: scan the real PC before selecting local models or speech engines.
10. Honest capability status: design, implemented, tested and verified are distinct states.

## 3. System diagram

```mermaid
flowchart TD
    U[User: text / push-to-talk / dashboard] --> M[MAXIMUS: intent and user context]
    M --> F[FALCON: planner, dispatcher, reviewer]
    F --> R[Policy and approval gate]
    R -->|approved or low-risk allowed| S[Shared runtime and task queue]
    R -->|approval required| AP[User approval center]
    AP --> S
    S --> A1[BLAZE: PC and browser]
    S --> A2[ARES: research and evidence]
    S --> A3[TITAN: finance and paper trading]
    S --> A4[AXEL: software engineering]
    S --> A5[HUNTER: business and e-commerce]
    S --> A6[NOLAN: creative and marketing]
    S --> A7[ORION: system and security oversight]
    S --> SK[Skill engine]
    S --> MEM[Memory and knowledge engine]
    S --> MOD[Model manager: Groq / Gemini / optional local]
    A1 --> T[Central tool registry and platform adapters]
    A2 --> T
    A3 --> T
    A4 --> T
    A5 --> T
    A6 --> T
    A7 --> T
    T --> PC[Windows / visible browser / approved workspace]
    S --> DB[(Local SQLite, files and audit)]
    DB --> F
    F --> M
    M --> U
    O[ORION: security, resource and recovery oversight] -. monitors .-> R
    O -. monitors .-> S
    O -. monitors .-> DB
```

MAXIMUS and FALCON are central roles. The seven specialist roles are BLAZE, ARES, TITAN, AXEL, HUNTER, NOLAN and ORION. ORION also provides cross-cutting oversight; it is not a replacement for central permission enforcement. Every tool call must pass the central policy/registry and the adapter's own validation.

## 4. Nine agent contracts

| Agent | Primary ownership | Core outputs |
|---|---|---|
| MAXIMUS | User interaction, intent, user memory, final communication | Clarified intent, user-facing answer, preferences |
| FALCON | Planning, task decomposition, assignment, dependencies, review | Plans, task graph, status, verified report |
| BLAZE | Visible PC/browser operations | Action result, screenshots/evidence, operation status |
| ARES | Research, evidence, source quality | Research report, source list, confidence and caveats |
| TITAN | Finance analysis, halal-screening research, paper trading | Calculations, watchlists, paper journal, risk report |
| AXEL | Software engineering and approved workspace operations | Design, diffs, code, build/test evidence |
| HUNTER | Business development, public leads, e-commerce operations | Verified lead records, proposals, sales workflows |
| NOLAN | Creative direction, media and marketing assets | Creative briefs, copy, storyboards, design specifications |
| ORION | System health, security, policy oversight, audit and recovery | Health reports, security findings, approval/risk findings |

Agents are role profiles and scoped execution contexts, not independent always-on processes. A shared runtime schedules their model calls and tools under bounded concurrency.

## 5. Skill system

All major skill departments are in scope: coding/software engineering, trading/investing research, finance/accounting, business/entrepreneurship, research/intelligence, PC automation, data/analytics, e-commerce, marketing/SEO, creative/media, productivity/personal assistance, and system/security.

Every individual skill package must declare: ID, name, version, owner agent, description, prerequisites, knowledge/instructions, workflow, examples, required tools, memory access, permissions, input schema, output schema, quality checks, source references and compatibility. Skill packages are declarative by default; executable extensions require separate review and explicit enablement. See [Full Skill Catalogue](FULL_SKILL_CATALOG.md).

## 6. Memory architecture

The product has **eight memory categories** and **five access scopes**. These are separate concepts, not eight independent permission domains.

Categories:
1. User preferences/profile/goals.
2. Agent-private working memory.
3. Team-shared decisions and procedures.
4. Project requirements, decisions and progress.
5. Knowledge/reference records.
6. Episodic task/activity records.
7. Finance/trading research and paper-trading records.
8. User feedback and corrections.

Access scopes:
- user
- agent_private
- team_shared
- project
- knowledge

Activity, finance/trading and feedback are record categories stored within the appropriate access scope and governed by category-specific rules. SQLite is the initial primary store. Local-first is approved; encrypted cloud backup is not part of the initial default and may only be added later as an optional explicit setting. Secrets must never be stored in memory. See [Memory Specification](MEMORY_SPECIFICATION.md).

## 7. Model and resource policy

- Groq is the preferred hosted primary when configured and available.
- Gemini is a supported secondary provider and vision-capable route where the selected model/API supports it.
- A local model is optional and must not be selected until actual CPU, RAM, GPU/VRAM and disk are scanned.
- Start with one concurrent model task and bounded queues.
- Do not run nine separate models.
- Use task capability, provider availability, context needs, latency, quotas, privacy and resource limits for routing.
- Store provider credentials in the operating-system credential vault, never in source control or ordinary memory.
- No silent model/runtime installation or OS configuration changes.
- Provider failure must be visible; no fabricated fallback success.

See [Model Strategy](MODEL_STRATEGY.md).

## 8. Trading boundary

TITAN may perform market education, company/sector research, fundamental and technical analysis, portfolio calculations, dividend research, risk analysis, Shariah-screening research with cited methodology, strategy backtesting and simulated paper trading. Paper-trading records must be clearly labelled simulated and retain market-data timestamps/sources. No brokerage login, live order placement, deposit, withdrawal, transfer or custody of financial credentials. The approved trading scope is research + paper trading.

## 9. Execution and autonomy

Operating modes: Chat, Agent, Operator, Project, Research and Autonomous. Autonomous mode is limited to explicitly configured, low-risk internal workflows with budgets, timeouts, audit and an emergency stop.

Execution pipeline:

`User → MAXIMUS → FALCON plan → policy → approval if required → shared runtime → skill + model + tool registry → adapter → result/evidence → review → MAXIMUS`

Approval required before: external messages, public publishing, form submissions that create external effects, purchases/payments/transfers, live financial actions (which remain unsupported), destructive file operations, software installation, admin/system/security/account changes and public deployments. Never extract passwords, OTPs, cookies, private keys or bypass security prompts.

Emergency Stop blocks new work, cancels queued work and requests cooperative cancellation of active work. Some OS/provider calls cannot be instantly interrupted; the UI must disclose that limitation.

## 10. PC and browser operation

BLAZE uses visible, user-scoped desktop and browser controls. Supported operations are determined by the registered adapter catalogue and actual platform capability. Workspace file changes use proposal → diff → approval → backup → apply → verification. Terminal commands remain allowlisted, workspace-bound, time-bounded and approved. Browser actions require recognized foreground browser context, public HTTPS restrictions, fresh screenshots for visual target approval and separate approval for consequential actions.

No hidden browser session extraction, cookie/password/OTP access, stealth, security bypass or unrestricted shell.

## 11. Dashboard requirements

The desktop-first responsive dashboard includes:
1. Quiet MAXIMUS home/chat and push-to-talk control.
2. Agent Army and individual agent status/workspaces.
3. Tasks, plans, runs, dependencies and results.
4. Projects and workspace context.
5. Skills Library and skill details/versions.
6. Memory Center with search, scope, review, edit, archive and delete.
7. PC Operator.
8. Visible Browser Operator.
9. Coding Studio with diffs, approvals and terminal results.
10. Trading & Finance with research and paper journal.
11. Research and Knowledge Center.
12. Business and E-commerce Center.
13. Scheduler.
14. System Monitor.
15. Security Center, approvals, audit and persistent Emergency Stop.
16. Settings for models, voice, resource limits and privacy.

Use lightweight animations, distinct agent identities/colours, clear statuses and no heavy 3D requirement. Mobile is responsive viewing/control of dashboard functions, not a requirement for remote unattended PC control.

## 12. Data and persistence

SQLite is the primary structured database. Existing schema and migrations must be preserved and extended; never reset user data to apply an upgrade. Local generated data, memory, logs, backups, keys and project content must be excluded from Git. Audit records must capture actor, task, action, target, approval, outcome and timestamp without recording secrets.

## 13. Quality and capability truth

Every skill defines quality checks. Every execution reports status, evidence, errors, limitations and verification state. Distinguish:
- designed
- scaffolded
- implemented
- tested
- verified on target Windows PC

Do not label a capability complete solely because a folder, profile, prompt or UI card exists.

## 14. Approved defaults and non-goals

Approved: all skill departments; research + paper trading; local-first memory; shared model runtime; Groq preferred primary, Gemini secondary; one concurrent model task initially; visible PC/browser operations; no app-specific API connectors; push-to-talk voice with text fallback; hardware scan before local model choice.

Non-goals: nine always-on models, unrestricted shell, hidden PC operation, automatic live trading, credential extraction, stealth, forced installation, unapproved destructive actions, or claiming a Windows release before real-device verification.

## 15. Implementation gate

No feature implementation is authorized by this document alone until the specification set is reconciled with existing files and the user requests development. The approved development sequence is in [Implementation Roadmap](IMPLEMENTATION_ROADMAP.md). The repository audit must determine reuse vs. additions before changing code.
