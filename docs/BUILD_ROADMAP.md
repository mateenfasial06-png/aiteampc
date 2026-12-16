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
- [x] Persistent SQLite task database (initial schema; migrations still pending)
- [x] Agent registry loaded from configuration
- [x] Health endpoint and loopback configuration guard (structured logs/expanded validation pending)
- [x] Fail-closed emergency-stop state (authenticated approval workflow pending)

## Milestone 4 — Orchestration and memory
- [ ] FALCON task routing, queue, retries and timeouts
- [ ] Agent-to-agent structured handoffs
- [x] Initial user-approved local memory CRUD API and dashboard controls (scope-limited; automated verification in progress)
- [ ] Full personal, agent-private, shared and project memory with migrations, provenance and policy enforcement
- [ ] MAXIMUS multi-turn chat, voice conversation and task intake

## Milestone 5 — Agent capabilities
- [ ] Implement specialist profiles and tools one at a time
- [ ] Workspace isolation and role-based permissions
- [ ] Unit and integration tests for every tool
- [ ] Human approval for all protected external actions

## Milestone 6 — Integrations, voice and operations
- [ ] Official OAuth/API integrations where available
- [ ] Voice STT/TTS adapters, spoken prompts, transcript correction and male voice selection where available
- [ ] Scheduler, reports, monitoring and backups
- [x] Root Windows local launcher and quick-start guide (developer setup only; not a native desktop app)
- [x] Root main.py bootstrap launcher (first-run wizard still pending)
- [ ] Native desktop shell / Windows packaging (operator docs are in progress)
- [ ] Security, resource and recovery tests

## Current truth
The latest completed Windows CI run passed **38 backend tests**, the Python launcher compile check, dependency installation, and the dashboard JavaScript syntax check. This is automated CI only; it does not replace testing on the user's actual PC.

Implemented since the original foundation: root bootstrap launcher, Groq/Gemini provider chat and keyring slots, memory CRUD, approval-record CRUD, PC inventory, resource estimates, opt-in Windows desktop controls, foreground-window title lookup, universal editor discovery/launch, and a user-selected read-only workspace preview. These are bounded features, not a complete autonomous agent system.

Still not implemented: real FALCON orchestration, independent agent workers, permission-enforced tool execution, authenticated local session, safe code editing, terminal runner, visual browser automation, voice, scheduler, reports/backup recovery, first-run wizard, native desktop shell and installer. Several dashboard pages remain previews/placeholders. Actual PC hardware, screen control, audio, voice, editor launch and clean-install behavior are not yet verified. See [Full Project Audit](FULL_PROJECT_AUDIT.md) for the complete dependency and release checklist.
