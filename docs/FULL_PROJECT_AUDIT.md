# AI Army — Full Project Audit

**Audit date:** 2026-12-16  
**Repository:** `mateenfasial06-png/aiteampc`  
**Scope:** Current `main` branch, runtime requirements, backend, dashboard, Windows launcher, configuration, documentation and latest GitHub Actions run.  
**ZIP/release:** Intentionally not created. This is a build audit, not a release sign-off.

## 1. Executive result

AI Army is a working **local foundation**, not yet a complete autonomous desktop AI operating system.

The latest completed passing Windows CI run at this audit update (run #323, ID `49745244259`) passed:
- Windows backend test suite: **86 passed**
- Dashboard JavaScript syntax check: **passed**
- Python launcher compile check: **passed**
- Runtime dependency installation: **passed**

The passing run includes IDE workspace launch, common install-root discovery, visible-window app switching, and safeguards for opening public HTTPS websites in the user's default browser.

The CI run does not prove real-device behavior. No physical Windows PC was available for this audit, so editor launch, actual mouse/keyboard/screen operation, microphone, audio, voice, GPU model inference, browser workflows and packaged installation remain unverified.

## 2. Current runtime requirements

The root `requirements.txt` currently contains seven pinned runtime dependencies:

| Package | Current purpose |
|---|---|
| `fastapi==0.115.12` | Local HTTP API |
| `uvicorn[standard]==0.34.2` | Local API server |
| `pydantic==2.11.4` | Request/response validation |
| `PyYAML==6.0.2` | Agent and skill configuration |
| `psutil==6.1.1` | Hardware/resource telemetry |
| `keyring==25.6.0` | Local provider-key storage |
| `PyAutoGUI==0.9.54` | Opt-in Windows desktop control |

Test-only packages `pytest==8.3.5` and `httpx==0.28.1` are installed by CI directly; they are not in the runtime requirements file.

**Do not add every possible future package now.** Dependencies should be added only when the corresponding feature is designed and implemented. The list below is a planning guide, not an instruction to install all of these packages.

| Future feature | Candidate dependency / approach | Decision |
|---|---|---|
| Native Windows desktop shell | `pywebview` + WebView2; evaluate `pyinstaller` for packaging | Add only after shell prototype |
| Local speech recognition | Compare Windows speech APIs, Vosk or Whisper-family options | Hardware/language benchmark first |
| Text-to-speech | Prefer installed Windows voices / SAPI first | No cloud voice by default |
| Local LLM inference | Evaluate Ollama as separate runtime or llama.cpp-compatible runtime | Select after CPU/RAM/GPU scan |
| Browser workflows | First use visible browser UI through the operator; evaluate Playwright only if needed | No third-party app API connectors |
| Scheduling | Windows Task Scheduler or a small internal scheduler | Add when scheduler is implemented |
| Structured logging | Python standard-library `logging` | No package required |
| Agent orchestration | Internal queue/state machine using SQLite and asyncio/threading where appropriate | No package required initially |
| File editing and backups | Standard library path/file operations with diff and backup review | No package required initially |

## 3. Implemented and partially implemented

| Area | Current state | Remaining limitation |
|---|---|---|
| Windows launcher | Root `main.py` creates `.venv`, installs requirements after confirmation, starts local API/dashboard and stops child processes | Not packaged as a native app; end-to-end installation/update/uninstall not tested |
| Backend | FastAPI, loopback-only host guard, health endpoint, per-launch local session token | Generic central permission enforcement across every tool is not complete |
| Database | SQLite with versioned migrations 1-7, audit events, workspace-change, terminal-command, agent-plan and conversation-history records | No full automated database backup/restore workflow |
| Nine agents | Nine registry profiles and skill prompt packs | Profiles are not nine autonomous agents; no live independent workers |
| Chat | Groq/Gemini multi-turn chat; conversation messages stored in SQLite; up to 20 recent messages/12,000 characters passed as context; New chat resets the active thread | No conversation browser/resume UI after app reload, streaming, provider failover, token/cost budget or local model runtime |
| Tasks | Local task create/list/update/delete; FALCON can generate saved 1-8 step plans assigned to registered agents and owner can approve/reject | Approved plans can be explicitly enqueued and started by the user. A background model-only worker runs specialist steps sequentially, passes prior results forward, persists per-step attempts/results, retries a provider call once, and supports cancellation and Emergency Stop. It has no desktop, browser, terminal or external-account tools. In-flight HTTP requests cannot be forcibly interrupted; late results are discarded after cancellation. Deadlines, persistent worker recovery/resume, tool-capable agents and independent always-on processes remain unimplemented |
| Memory | Basic CRUD and global/agent selection for chat context | No complete private/shared/project memory architecture, provenance, retention or migrations |
| Approvals | Exact workspace edit proposals and terminal command proposals are bound to immutable IDs and explicit decisions; FALCON plans have saved approve/reject status | Plan approval alone does not execute tasks; explicit Start is a separate action. Model-only runs are executable, while other tool classes still need proposal-to-execution enforcement |
| Emergency stop | Disables desktop operator, cancels active terminal processes and locks terminal execution until backend restart; typing cancels at chunk checkpoints | A PyAutoGUI call already in progress cannot always be interrupted immediately; no agent queue exists yet |
| PC scanner | Read-only Windows hardware/OS, audio/display enumeration and registered software inventory | No verified GPU VRAM/temperature or complete portable-app inventory |
| Resource manager | Conservative RAM/CPU-based concurrency estimate | Estimates only; no model benchmark or real workload scheduler |
| Universal editor discovery | Allowlisted editor/CLI detection from PATH, common Windows install roots and Start Menu shortcuts; selected workspace can be passed to discovered editors where supported | No version detection; portable and uncommon custom installs may be missed |

| Desktop operator | Opt-in Windows screen capture, mouse, ASCII typing, limited hotkeys, scroll, foreground title, visible-window listing/app switching, and user-initiated public HTTPS opening in the default browser | No visual reasoning loop, page/DOM inspection, form automation, Unicode input or reliable hard interrupt |
| Workspace | Persisted user-selected folder; bounded UTF-8 previews; AXEL proposal/diff/approval/apply, local backup and proposal-based restore | Existing UTF-8 text files only (200 KB); no new-file creation or deletion; filesystem race hardening and real-PC QA remain |
| Terminal runner | Fixed Python/pytest, Git, Node/npm and .NET command allowlist; exact proposal approval, selected-workspace cwd, 120-second timeout, 24 KB output cap and Emergency Stop cancellation | No arbitrary shell, admin commands, package install or unrestricted process control |
| Dashboard | Responsive dark UI, agent cards, tasks, PC scan, operator, project/workspace, memory/settings/approval views | Several views remain placeholders/demo UI; no browser visual/accessibility QA |
| Security config | Role profiles, per-launch local session token, request middleware and structured audit events | YAML permission profiles are not yet enforced by one central tool executor across all actions |
| CI | Windows backend tests and dashboard JS syntax check | No lint/type checks, dependency security scan, packaging tests or real UI automation |

## 4. Important gaps and inconsistencies found

1. **Master requirements now includes an implementation-status appendix.** Keep the product specification intact and continue updating the appendix as features are verified.
2. **No external app connectors.** The current product decision remains no GitHub/Vercel/Gmail/WhatsApp API connectors or API tokens. Use the user's visible, signed-in browser session for approved website workflows. Groq/Gemini are model providers, not app integrations.
3. **Desktop emergency stop is not a hard real-time interrupt.** Active typing cancels at chunk checkpoints and terminal processes are terminated, but an in-flight PyAutoGUI click/screenshot or other OS call may complete before stop takes effect.
4. **Approval enforcement is feature-specific, not yet universal.** File edits and terminal commands have bound proposal/approval/execution flows; all other tool actions still need the same central enforcement.
5. **Task and agent screens must not imply live work.** Agent cards are profiles; FALCON run cards show on-demand model-only execution, not nine always-on independent processes.
6. **No full manual Windows test has been run.** CI uses mocks for desktop/editor operations; it cannot prove the user's installed apps, display behavior, or real project workflows.

## 5. Build order — remaining work to reach the full product

### Phase A — Foundation correctness and security
- [ ] Add a current implementation-status appendix to master requirements.
- [x] Align Python minimum to 3.11.
- [x] Add database schema versioning/migrations.
- [x] Add random per-launch local API session token and protect API endpoints.
- [x] Add structured audit log and terminal cancellation path.
- [ ] Enforce permission profiles centrally before every tool execution.
- [x] Migrate FastAPI startup to lifespan.
- [x] Fix PC scanner/dashboard audio-display field mismatch.
- [ ] Complete manual Windows validation and harden interruption of in-flight desktop calls.

### Phase B — Universal coding operator
- [x] Expand editor/runtime inventory across PATH, common install roots and Start Menu shortcuts (versions and uncommon portable installs remain).
- [x] Keep OpenCode and other CLI agents distinguishable from GUI editors.
- [x] Open the selected editor with the selected project folder where supported.
- [x] Add workspace-aware file reading and approval-based editing with diff, backup and proposal-based restore.
- [x] Add restricted terminal execution with allowlists, exact approval, timeout, output cap and selected-workspace cwd.
- [x] Add approved pytest/npm/.NET test/build and Git status/diff command options (actual project-specific runs still need user testing).
- [ ] Add new-file creation and richer project-wide patch workflows with the same safeguards.

### Phase C — Real agent system
- [ ] Implement MAXIMUS voice, natural-language task intake and conversation resume/history browser.
- [x] Add FALCON draft-plan generation (1-8 validated specialist steps), persistent plan storage and explicit approve/reject; approval does not execute tasks.
- [x] Add MAXIMUS multi-turn Groq/Gemini chat with local SQLite conversation history and bounded recent context.
- [x] Implement persistent FALCON task queue, dependency ordering, explicit user-started model-only workers, saved results, one retry, cancellation and Emergency Stop.
- [ ] Implement tool-capable FALCON execution with central permission checks, task deadlines and reviewed action proposals.
- [x] Add sequential model-result handoffs between assigned specialist steps.
- [ ] Add structured tool handoffs with budgets, deadlines and verification.
- [ ] Add shared, private, personal and project memory with access enforcement.
- [ ] Add provenance, task history, evidence and real status transitions.
- [ ] Connect each specialist agent to only its allowed tools.

### Phase D — PC and browser operator
- [ ] Build screenshot → visual interpretation → action → verification loop.
- [x] Add safe visible-window listing and app switching; universal app workflows remain.
- [x] Add user-initiated public HTTPS URL opening in the system default browser; no external app API connectors.
- [ ] Add visual browser reading and user-confirmed actions for GitHub/Vercel and other websites.
- [ ] Add upload/deploy verification and rollback guidance.
- [ ] Add reliable stop, action preview, timeout and recovery behavior.

### Phase E — Voice and local model
- [ ] Complete hardware scan on the target PC.
- [ ] Benchmark hosted and local model choices against real RAM/CPU/GPU.
- [ ] Implement optional local model runtime only if the hardware supports it.
- [ ] Add speech-to-text and installed Windows text-to-speech voices.
- [ ] Add push-to-talk, transcript correction, cancel/interrupt and text fallback.
- [ ] Confirm male-sounding voice availability on the actual Windows installation; never assume a voice exists.

### Phase F — Operations and release
- [ ] Scheduler with safe defaults, quiet hours, timeouts and no duplicate jobs.
- [ ] Daily reports, logs, monitoring and failure notifications.
- [ ] Backups, restore and data-retention controls.
- [ ] Complete first-run setup wizard and permission review.
- [ ] Native Windows desktop shell and installer/uninstaller.
- [ ] UI accessibility, responsive layout and real-browser QA.
- [ ] Dependency/license/security review and clean-install test.
- [ ] Test on the user's actual PC, then prepare the final ZIP.

## 6. Required release acceptance tests

- [ ] Fresh Windows 10/11 64-bit install with Python/runtime prerequisites checked.
- [ ] First launch, dependency install, restart, shutdown and update path.
- [ ] No LAN exposure; local session token required for privileged actions.
- [ ] Emergency stop blocks new work and interrupts/cancels supported in-flight work.
- [ ] All nine agent roles and permissions match the agreed specification.
- [ ] A task can be planned, assigned, executed, handed off, verified and audited.
- [ ] Workspace path traversal, symlink, secret-file and overwrite protections pass.
- [ ] Code edits show diffs and backups; tests/builds return real output.
- [ ] Editor detection and launch tested against the editors actually installed on the PC.
- [ ] Browser workflows tested without API tokens/connectors; approvals enforced.
- [ ] Provider-key storage, provider failure, missing internet and invalid-key cases tested.
- [ ] Voice permission, no-microphone fallback, speech interruption and installed voice selection tested.
- [ ] Resource use benchmarked on target hardware; no unapproved stress tests.
- [ ] Backup restore, clean uninstall and data-retention choices verified.
- [ ] Final ZIP starts on a clean Windows user account and does not require ChatGPT to remain open.

## 7. Final requirements-file decision

Keep one small root `requirements.txt` for packages the running app actually imports. Do not put optional voice engines, model runtimes, browser automation frameworks, packaging libraries or test-only packages into the runtime file before those features are selected and implemented.

When the relevant phase is built:
- add only the required pinned runtime package(s);
- document any separate external runtime (for example a local model server or WebView2);
- test installation on a clean Windows environment;
- remove unused packages;
- keep CI/test tools separate from the user's runtime install.

**Release status: NOT READY.** The current code is a tested foundation milestone, not the finished Full Operator / autonomous AI Army product.
