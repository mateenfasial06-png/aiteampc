# AI Army Build Roadmap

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
- [ ] Scoped personal, agent, shared and project memory
- [ ] MAXIMUS chat and task intake

## Milestone 5 — Agent capabilities
- [ ] Implement specialist profiles and tools one at a time
- [ ] Workspace isolation and role-based permissions
- [ ] Unit and integration tests for every tool
- [ ] Human approval for all protected external actions

## Milestone 6 — Integrations, voice and operations
- [ ] Official OAuth/API integrations where available
- [ ] Voice STT/TTS evaluation and male voice selection where available
- [ ] Scheduler, reports, monitoring and backups
- [ ] Windows startup/run scripts and operator documentation
- [ ] Security, resource and recovery tests

## Current truth
The FastAPI backend foundation has been tested in GitHub Actions on a Windows runner: 9 backend tests passed. The dashboard JavaScript syntax check also passed. This does not replace testing on the user's actual PC; hardware scanning, desktop packaging, browser rendering, and real-device integration remain unverified.

The dashboard is a static frontend preview. Its demo tasks are stored only in the current browser session. It does not yet run LLMs, access local PC files, connect to email/WhatsApp, or execute agent tools. Those require the backend, local setup, hardware audit and explicit account authorization.
