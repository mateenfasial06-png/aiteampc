# AI Army

A local-first personal AI workspace for Windows, with nine specialist agent profiles.

## Start

1. Download and extract the project ZIP.
2. Open the extracted folder in any editor or use PowerShell / Windows Terminal.
3. Install Python 3.11+.
4. Open a terminal in the extracted folder and run:

```bash
python main.py
```

On first launch, the single launcher creates a private `.venv`, installs the packages listed in the one root `requirements.txt`, starts the local API and dashboard, and opens the dashboard. Keep the terminal open while using AI Army; press Ctrl+C to stop it. Later launches reuse the installed environment.

## Included foundation

- Responsive dashboard with nine agent profiles and quick-access dock.
- Local FastAPI backend and SQLite task/memory storage.
- User-managed memory notes, optionally scoped to an agent.
- Groq/Gemini key slots stored in the operating system credential vault, with MAXIMUS multi-turn chat and recent conversation history saved locally.
- Read-only PC hardware/OS scan and registered Windows application inventory.
- Universal coding editor discovery from PATH, common Windows install roots and Start Menu shortcuts, with selected-workspace launch where supported.
- Opt-in Windows desktop control with screen capture, mouse, keyboard, active-window title reading, visible-window app switching and user-initiated public HTTPS website opening in the default browser.
- FALCON orchestration: generate and review up to eight specialist steps, explicitly approve and queue them, then explicitly start a persistent dependency-ordered model-only worker. Specialist outputs are handed to the next agent; run status, results, retries and cancellation are saved locally.
- User-selected local project workspace with bounded UTF-8 text previews and AXEL approval-based file editing, unified diffs, automatic backups and proposal-based restore.
- Restricted project terminal with a fixed command allowlist, exact-command approval, 120-second timeout, bounded output and Emergency Stop cancellation.
- Conservative resource estimates and local-only services.

## Final architecture

The repository now has a canonical shared-core layout under `core/`: agent catalogue, bounded runtime, FALCON routing contracts, fail-closed permission policy, tool registry, scoped memory, internal events, knowledge records, scheduler contracts, monitoring, recovery policy, voice adapter contracts and project context. The detailed folder map and action pipeline are documented in [AI Army Architecture](docs/AI_ARMY_ARCHITECTURE.md).

The shared core is initialized with the backend lifecycle and now registers the existing Windows desktop, visible-browser, IDE discovery, workspace file, terminal, hardware and resource adapters. Exact one-time approval tickets and a fail-closed policy boundary are present. Existing API endpoints are still being migrated to use this registry consistently; voice engines and live scheduler execution are not yet operational. Do not treat the architecture scaffold as proof that every capability is complete.

## Current limitations

This is an active build, not the completed autonomous AI operating system. FALCON can start approved plans through an explicit user action. Workers call the selected Groq/Gemini model for each specialist step, pass the prior result to the next step, save results, retry a failed model call once, and support cancellation/Emergency Stop. This first worker mode is analysis and report generation only: it has no PC, browser, terminal, email, account, publishing or payment tools. An in-flight provider HTTP request cannot be forcibly interrupted; cancellation is persisted immediately and its late result is discarded. The first-run profile wizard, live voice interface, full nine-agent tool orchestration, visual browser automation and native desktop installer are still being built. MAXIMUS conversation context continues within the active dashboard tab; the New chat control starts a fresh thread. Agent cards are role profiles, not nine always-on independent processes; FALCON invokes one specialist model call at a time when a run is explicitly started.

AXEL currently edits existing UTF-8 text files up to 200 KB inside the selected workspace. Every edit requires a proposal, review and explicit approval; a local backup is created before applying. Restore is a separate proposal. The terminal exposes only predefined Python/pytest, Git, Node/npm and .NET commands; no arbitrary shell or package-install command is exposed. Every exact command requires approval, runs only in the selected workspace, has a 120-second timeout and a 24 KB output cap. Emergency Stop terminates active terminal processes and locks further terminal execution until AI Army restarts.

The system scanner reads hardware/OS information and up to 500 registered Windows applications (name, version, publisher). The editor scanner checks a limited allowlist of PATH commands, common Windows install roots and Start Menu shortcuts; portable apps and uncommon custom installs may be missed. Workspace inspection reads only files under a folder explicitly selected by the user, with secrets and generated folders blocked. The browser operator currently opens user-entered public HTTPS URLs in the default browser; it does not yet inspect page contents or automate website forms. No GitHub, Vercel, Gmail, WhatsApp or other external app API connectors are used.

## Security

- Enter provider keys only in the local dashboard. Keys are stored via the OS credential vault and must never be committed to GitHub or pasted into chat.
- The API and dashboard bind to 127.0.0.1 only; do not expose them to your LAN or internet.
- Each launcher session creates a fresh random local API token, passes it to the dashboard through a one-time URL fragment, and keeps it in that browser tab's session storage. The backend fails closed when no token is configured; the public health endpoint is limited to startup checks.
- External messages, public publishing, software installation, destructive file operations, system changes, and financial actions require explicit approval.
- The finance profile is analysis-only. Automation defaults to disabled and emergency stop defaults to active.

See `AI_ARMY_MASTER_REQUIREMENTS.md` and `docs/` for the product plan and technical notes.
