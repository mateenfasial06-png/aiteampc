# AI Army Build Roadmap

**Product blueprint:** [Final voice-first product, first-run flow, animations and safety contract](AI_ARMY_FINAL_PRODUCT_BLUEPRINT.md).

This roadmap tracks implementation truthfully. A UI preview is not a running agent system.

## Milestone 0 — Requirements and repository foundation
- [x] Master requirements baseline
- [x] README and safe environment template
- [x] Agent registry and initial permissions policy
- [x] Scheduler defaults and nine agent workspace starters

## Milestone 1 — Dashboard foundation
- [x] Responsive Hybrid Dark dashboard shell
- [x] Overview, agent profiles, task manager and project views
- [x] Local demo task creation, completion and deletion
- [x] Security and integration status placeholders
- [x] Dashboard task manager wired to the local API with browser-session fallback\n- [x] Automated dashboard JavaScript syntax check in GitHub Actions
- [ ] Browser-based manual QA at desktop and mobile widths
- [ ] Accessibility and keyboard-navigation review

## Milestone 2 — PC audit and architecture selection
- [ ] Capture Windows build, CPU, RAM, GPU/VRAM and free disk
- [ ] Select compatible backend language and framework
- [ ] Benchmark candidate local model/runtime against available memory
- [ ] Document exact install and run commands for the target PC

## Milestone 3 — Backend foundation
- [x] API service and typed data models
- [x] Persistent SQLite database with versioned migrations and local audit events
- [x] Agent registry loaded from configuration
- [x] Health endpoint, loopback guard and per-launch local session authentication
- [x] Fail-closed emergency-stop state with terminal-process cancellation

## Milestone 4 — Orchestration and memory
- [x] FALCON structured draft-plan generation (1-8 steps), persistent plan review and explicit approve/reject; approval does not execute tasks
- [x] Persistent FALCON run queue from approved plans, dependency-ordered steps, duplicate-enqueue protection and cancellation
- [x] Explicit user-started model-only worker, sequential specialist handoffs, saved results, bounded retry and Emergency Stop cancellation
- [ ] Structured tool execution, role-bound permissions and full agent-to-agent workflows
- [x] Initial user-approved local memory CRUD API and dashboard controls (scope-limited; automated verification in progress)
- [ ] Full personal, agent-private, shared and project memory with migrations, provenance and policy enforcement
- [x] MAXIMUS multi-turn Groq/Gemini chat with SQLite conversation history, bounded recent context and New chat reset
- [ ] MAXIMUS voice conversation and natural-language task intake

## Milestone 5 — Agent capabilities
- [ ] Implement specialist profiles and tools one at a time
- [x] Launch a discovered coding IDE with the selected project folder where supported
- [ ] Full workspace isolation and role-based permissions
- [x] Selected-workspace UTF-8 file edit proposals, unified diff, explicit approval, backup and proposal-based restore
- [x] Restricted allowlisted terminal proposals with exact approval, timeout, output cap and emergency cancellation (latest CI verification pending)
- [ ] Unit and integration tests for every tool
- [ ] Human approval for all protected external actions

## Milestone 6 — Integrations, voice and operations
- [x] First visible-browser operator milestone: filter/focus supported browser windows, capture visible browser screen, navigate active browser to public HTTPS URLs, and user-triggered coordinate click/type/keypress/scroll guarded to a recognized foreground browser; no external app API connectors or app-specific tokens\n- [x] Read-only Gemini screenshot vision: analyze a fresh screenshot from the active supported browser and return structured visual target suggestions; no automatic clicking\n- [ ] OCR fallback, calibrated target overlays, multi-step browser task planning and approval-gated action proposals
- [ ] Voice STT/TTS adapters, spoken prompts, transcript correction and male voice selection where available
- [ ] Scheduler, reports, monitoring and backups
- [x] Root Windows local launcher and quick-start guide (developer setup only; not a native desktop app)
- [x] Root main.py bootstrap launcher (first-run wizard still pending)
- [ ] Native desktop shell / Windows packaging (operator docs are in progress)
- [ ] Security, resource and recovery tests

## Current truth
Latest verified Windows CI run #343 passed dashboard JavaScript syntax. Run #344 exposed one incorrect test fixture (98 passed, 1 failed); the fixture was corrected. Gemini screenshot-vision and test changes are now awaiting CI. Earlier Windows CI #335 passed 88 backend tests. The schema-v7 FALCON model-only worker, sequential specialist handoffs, provider-slot persistence, bounded retry, cancellation and Emergency Stop are included. CI does not replace testing on the user's actual PC.

Implemented since the original foundation: root bootstrap launcher, Groq/Gemini provider chat and keyring slots, memory CRUD, versioned SQLite migrations (schema v6) and local audit events, MAXIMUS multi-turn conversation history, FALCON draft planning, approval, persistent dependency-ordered queue, explicit model-only worker start, specialist result handoffs and saved execution status, per-launch local session authentication, PC inventory, resource estimates, opt-in Windows desktop controls, foreground-window title lookup, CI-verified visible-window app switching, and a guarded visible-browser operator for supported browser windows (user-triggered HTTPS navigation, screenshot, coordinate click, ASCII typing and keypress; no DOM, cookies or autonomous clicking; Gemini screenshot analysis now returns read-only visual suggestions), user-initiated public HTTPS browser launch, expanded universal editor discovery/launch with selected-workspace opening, persistent selected workspace, AXEL approval-based file edits with diff/backup/restore, and an allowlisted terminal runner with exact-command approval, timeout/output limits and Emergency Stop cancellation. These are bounded features, not a complete autonomous agent system.

Still not implemented: tool-capable FALCON workers, independent always-on agent processes, unified permission enforcement across all tools, full visual browser automation (Gemini read-only screenshot analysis is implemented; no OCR fallback, target overlays, or autonomous workflows yet), voice, scheduler, reports/backup recovery, first-run wizard, native desktop shell and installer. Several dashboard pages remain previews/placeholders. Actual PC hardware, screen control, audio, voice, editor launch and clean-install behavior are not yet verified. See [Full Project Audit](FULL_PROJECT_AUDIT.md) for the complete dependency and release checklist.
