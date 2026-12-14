# AI Army

A local-first personal AI operating system for Windows, built around nine coordinated specialist profiles.

## Run with one file

1. Download the repository ZIP from GitHub and extract it, or clone the repository.
2. Open the extracted project root folder in VS Code.
3. Install Python 3.11+ on Windows and ensure the python command works in the VS Code terminal.
4. Open Terminal → New Terminal and run:

```bash
python main.py
```

5. On first run, main.py creates .venv and installs requirements.txt plus requirements-voice.txt (including voice input/output modules).
6. In VS Code, choose Run and Debug → “AI Army — Run main.py”, or right-click main.py and choose Run Python File.
7. AI Army starts its API and dashboard on loopback only, then opens the local dashboard in your browser.
8. Keep the terminal open while using the app. Press Ctrl+C in that terminal to stop both services.

Dependency files: root requirements.txt installs the backend and Windows speech output; requirements-voice.txt installs speech input dependencies. VS Code launch configuration is in .vscode/launch.json. The optional VS Code setup task is in .vscode/tasks.json.

The old START_AI_ARMY.bat / STOP_AI_ARMY.bat launchers remain available as an alternative.

## Current implementation

- Responsive Hybrid Dark dashboard with nine agent profiles and an interactive agent dock.
- Local FastAPI backend and SQLite task/memory storage.
- Explicit user-managed memory notes, scoped by agent.
- Groq/Gemini provider key slots stored through the operating system credential vault via Python keyring.
- User-triggered, read-only hardware/OS scanner, registered Windows software catalogue (names/versions/publishers), and conservative resource estimates.
- Local-only API and dashboard servers; no LAN exposure.
- Provider/chat settings are disabled on hosted preview; configure secrets only in the local app.

## Important status boundaries

The one-file launcher is implemented, but this repository is still an early foundation release. The animated first-run setup wizard, saved preferred-name profile, automatic first-run scan flow, live voice/STT/TTS, full nine-agent orchestration, safe PC operator, and native desktop installer are not yet complete. Agent cards are profiles, not nine running model processes.

The scanner reports hardware/OS basics, disk capacity, and up to 500 registered Windows applications (name/version/publisher only). It may miss portable apps and does not inventory every driver, audio device, monitor, or startup item. It does not read personal files, passwords, browser cookies, or private documents.

## Security

- Never commit API keys, passwords, OTPs, private keys, or access tokens.
- Groq/Gemini keys should be entered only into the local app and stored in the OS credential vault.
- Backend binds to 127.0.0.1 only. Do not expose it to your Wi-Fi network or internet.
- External messages, public publishing, software installation, destructive file operations, system changes, and financial actions require explicit user approval.
- The finance agent is analysis-only; it must not place trades or move funds.
- Automation defaults to disabled; emergency stop defaults to active.

## Troubleshooting

- If package installation fails, check internet access and the terminal output.
- If port 8000 or 5500 is occupied, close the other app using it and rerun. AI Army will not kill an unrelated process.
- Local logs are written to data/logs/backend.log and data/logs/dashboard.log.
- The .venv, local database, scan reports, logs and .env are excluded from Git by .gitignore.

See the master requirements, build roadmap, final product blueprint, and local quick start.
