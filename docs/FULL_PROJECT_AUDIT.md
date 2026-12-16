# AI Army — Full Project Audit

**Audit date:** 2026-12-16  
**Repository:** `mateenfasial06-png/aiteampc`  
**Scope:** Current `main` branch, runtime requirements, backend, dashboard, Windows launcher, configuration, documentation and latest GitHub Actions run.  
**ZIP/release:** Intentionally not created. This is a build audit, not a release sign-off.

## 1. Executive result

AI Army is a working **local foundation**, not yet a complete autonomous desktop AI operating system.

The latest completed GitHub Actions run (run ID `49732898297`) passed:
- Windows backend test suite: **38 passed**
- Dashboard JavaScript syntax check: **passed**
- Python launcher compile check: **passed**
- Runtime dependency installation: **passed**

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
| Backend | FastAPI, loopback-only host guard, health endpoint | No authenticated per-session access token |
| Database | SQLite tables for tasks, memories, approvals and system state | No schema migration/versioning or backup/restore workflow |
| Nine agents | Nine registry profiles and skill prompt packs | Profiles are not nine autonomous agents; no live independent workers |
| Chat | Groq/Gemini provider calls; API keys saved through OS keyring; one-turn chat route | No robust multi-turn conversation manager, streaming, provider failover, token/cost budget or local model runtime |
| Tasks | Local task create/list/update/delete | Only queued/completed states; no worker queue, running/failed/waiting states, retries, deadlines or handoffs |
| Memory | Basic CRUD and global/agent selection for chat context | No complete private/shared/project memory architecture, provenance, retention or migrations |
| Approvals | Approval request records and approve/reject decisions | Approval is not connected to a real tool execution engine |
| Emergency stop | Sets fail-closed system state and disables desktop control | No autonomous queue exists to cancel yet; does not currently guarantee interruption of an in-flight desktop call |
| PC scanner | Read-only Windows hardware/OS and registered software inventory | No verified GPU VRAM, temperature, audio/display enumeration or complete portable-app inventory |
| Resource manager | Conservative RAM/CPU-based concurrency estimate | Estimates only; no model benchmark or real workload scheduler |
| Universal editor discovery | Allowlisted editor/CLI detection from PATH and Start Menu shortcuts; launch by discovered ID | Not a complete inventory; no version detection, no all-install-location search, no project open/edit/run workflow |
| Desktop operator | Opt-in Windows screen capture, mouse, ASCII typing, limited hotkeys, scroll and foreground title | No visual reasoning loop, natural-language planner, Unicode input, reliable hard interrupt or browser workflow |
| Workspace | User-selected folder; bounded read-only file list and UTF-8 previews | No editing, patch/diff, backups, file creation, terminal or test execution |
| Dashboard | Responsive dark UI, agent cards, tasks, PC scan, operator, project/workspace, memory/settings/approval views | Several views remain placeholders/demo UI; no browser visual/accessibility QA |
| Security config | Role profiles and approval policy files | YAML permissions are not yet enforced by a central tool executor; no session token/audit trail |
| CI | Windows backend tests and dashboard JS syntax check | No lint/type checks, dependency security scan, packaging tests or real UI automation |

## 4. Important gaps and inconsistencies found

1. **Master requirements status is stale.** It still says implementation has not started, although the launcher, backend, dashboard and local operator exist.
2. **ORION role conflict.** Current registry/docs call ORION an Integration Manager. The agreed product direction is ORION as System/Security Manager. This must be made consistent in registry, skills, permissions, dashboard and master requirements.
3. **No external app connectors.** The current product decision is no GitHub/Vercel/Gmail/WhatsApp API connectors or API tokens. Use the user's visible, signed-in browser session for approved website workflows. Groq/Gemini are model providers, not app integrations.
4. **Runtime minimum mismatch.** README says Python 3.11+, but root launcher currently checks Python 3.10+. Align the check and documentation.
5. **PC scan UI expects audio/display fields** but the current scanner does not return those fields. Remove the misleading counters or implement real enumeration.
6. **Workspace selection is in-memory only.** The user must select the folder again after restarting the backend. This is safer than silently restoring access, but must be explained in the UI.
7. **Desktop emergency stop is not a hard real-time interrupt.** A running PyAutoGUI call may complete or raise before the stop request obtains the same lock. Add an independent cancellation/stop mechanism before autonomous control.
8. **Localhost is not authentication.** The API binds to loopback and CORS is restricted, but there is no per-session token. Add a random local session token before privileged desktop/browser/file-write tools are enabled.
9. **Approval records do not enforce execution.** A stored “approved” status currently does not authorize a concrete, bound, one-time tool operation. Build a proposal → review → scoped execution → result/audit flow.
10. **Task and agent screens must not imply live work.** Agent cards are profiles; task records are local CRUD, not a running agent queue.
11. **FastAPI startup uses deprecated `on_event`** and CI reports three warnings. Migrate to lifespan handling.
12. **No full manual Windows test has been run.** The test suite uses mocks for desktop/editor operations; it cannot prove the real user's installed apps or display behavior.

## 5. Build order — remaining work to reach the full product

### Phase A — Foundation correctness and security
- [ ] Update the master requirements status and reconcile ORION's role.
- [ ] Remove stale roadmap statements and align all documentation with current code.
- [ ] Align Python minimum to 3.11.
- [ ] Add database schema versioning/migrations.
- [ ] Add random per-session local API token and protect privileged endpoints.
- [ ] Add independent emergency-stop/cancellation path and action audit log.
- [ ] Enforce permission profiles centrally before any tool execution.
- [ ] Migrate FastAPI startup to lifespan; remove CI deprecation warnings.
- [ ] Fix PC scanner/dashboard audio-display field mismatch.

### Phase B — Universal coding operator
- [ ] Improve editor/runtime inventory: PATH, Start Menu, known install roots and versions.
- [ ] Keep OpenCode and other CLI agents distinguishable from GUI editors.
- [ ] Open the selected editor with the selected project folder.
- [ ] Add workspace-aware file reading, then safe editing with automatic backups.
- [ ] Show proposed diffs and require approval for risky overwrites.
- [ ] Add terminal execution with command allowlists, timeouts, output capture and working-directory restrictions.
- [ ] Add test/build execution and verified results.
- [ ] Support Git workflows through the visible browser/installed Git UI; no app API connector.

### Phase C — Real agent system
- [ ] Implement MAXIMUS multi-turn conversation and task intake.
- [ ] Implement FALCON planner, task queue, dependencies, retries, timeouts and result review.
- [ ] Add real agent handoffs with structured inputs/outputs and bounded budgets.
- [ ] Add shared, private, personal and project memory with access enforcement.
- [ ] Add provenance, task history, evidence and real status transitions.
- [ ] Connect each specialist agent to only its allowed tools.

### Phase D — PC and browser operator
- [ ] Build screenshot → visual interpretation → action → verification loop.
- [ ] Add safe active-window/app switching and universal app workflows.
- [ ] Add visible browser navigation and user-confirmed actions for GitHub/Vercel and other websites.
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
