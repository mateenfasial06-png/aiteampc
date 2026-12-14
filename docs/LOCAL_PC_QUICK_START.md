# AI Army — Local PC Quick Start

## One-file start (recommended)

1. Download the repository ZIP from GitHub and extract it.
2. Open the extracted project root folder in VS Code.
3. Install Python 3.11+ and make sure python works in the VS Code terminal.
4. Select Terminal → New Terminal and run:

```bash
python main.py
```

5. On first run, approve creation of .venv and installation of the pinned backend packages.
6. The launcher starts the API and dashboard on 127.0.0.1 and opens the dashboard.
7. Keep the terminal open. Press Ctrl+C in it to stop AI Army.

## Alternative

Double-click START_AI_ARMY.bat to use the older Windows launcher. Use STOP_AI_ARMY.bat to stop services started by that launcher.

## Configure AI

Open AI Core & Settings in the local dashboard. Enter a Groq API key in Slot 1 and choose Save securely, then test the connection. The key is stored using the OS credential vault; it is not saved in GitHub, browser local storage, or chat. Never paste keys into ChatGPT or commit them.

## Local addresses

- Dashboard: http://127.0.0.1:5500
- API health: http://127.0.0.1:8000/api/v1/health
- Logs: data/logs/backend.log and data/logs/dashboard.log

Both services bind to loopback only and are not exposed to the local Wi-Fi network.

## Current limitations

This milestone provides a one-file launcher for the existing dashboard/backend. The animated first-run setup wizard, preferred-name profile, automatic first-run scan, full software inventory, voice engine, complete agent orchestration, PC operator and native desktop installer are still under development. The PC scanner currently collects a limited read-only hardware/OS snapshot and does not read personal files.
