# AI Army

A local-first personal AI workspace for Windows, with nine specialist agent profiles.

## Start

1. Download and extract the project ZIP.
2. Open the extracted folder in VS Code.
3. Install Python 3.11+.
4. Open the VS Code terminal and run:

```bash
python main.py
```

On first launch, the single launcher creates a private `.venv`, installs the packages listed in the one root `requirements.txt`, starts the local API and dashboard, and opens the dashboard. Keep the terminal open while using AI Army; press Ctrl+C to stop it. Later launches reuse the installed environment.

## Included foundation

- Responsive dashboard with nine agent profiles and quick-access dock.
- Local FastAPI backend and SQLite task/memory storage.
- User-managed memory notes, optionally scoped to an agent.
- Groq/Gemini key slots stored in the operating system credential vault.
- Read-only PC hardware/OS scan and registered Windows application inventory.
- Conservative resource estimates and local-only services.

## Current limitations

This is an early foundation release, not the completed autonomous AI operating system. The first-run profile wizard, automatic first-run scan flow, live voice interface, complete nine-agent orchestration, PC operator, and native desktop installer are not yet implemented. Agent cards are profiles, not nine independent running models.

The scanner reads hardware/OS information and up to 500 registered Windows applications (name, version, publisher). Portable apps may be missed. It does not read personal documents, passwords, browser cookies, or private files.

## Security

- Enter provider keys only in the local dashboard. Keys are stored via the OS credential vault and must never be committed to GitHub or pasted into chat.
- The API and dashboard bind to 127.0.0.1 only; do not expose them to your LAN or internet.
- External messages, public publishing, software installation, destructive file operations, system changes, and financial actions require explicit approval.
- The finance profile is analysis-only. Automation defaults to disabled and emergency stop defaults to active.

See `AI_ARMY_MASTER_REQUIREMENTS.md` and `docs/` for the product plan and technical notes.
