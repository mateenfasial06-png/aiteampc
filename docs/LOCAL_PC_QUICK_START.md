# AI Army — Quick Start

1. Download the project ZIP and extract it.
2. Open the folder containing `main.py` in VS Code.
3. Install Python 3.11+.
4. Open the VS Code terminal and run:

```bash
python main.py
```

On first launch, AI Army creates `.venv` and installs the packages from the single root `requirements.txt`. Approve the installation when prompted. The dashboard opens automatically.

For later launches, run the same command. Dependencies are checked locally and are not reinstalled unless `requirements.txt` changes. Keep the terminal open while the app runs; Ctrl+C stops both local services.

## Configure an AI provider

Open AI Core & Settings in the local dashboard. Enter a Groq or Gemini key and choose Save securely. Keys are stored using the Windows credential vault, not in GitHub or browser storage. Never paste keys into ChatGPT or commit them.

## Local services

- Dashboard: http://127.0.0.1:5500
- API health: http://127.0.0.1:8000/api/v1/health
- Logs: `data/logs/`

Both services are restricted to this PC (127.0.0.1).

## Current scope

The current release is a foundation: agent profiles, task/memory storage, provider setup, read-only PC scan and basic resource estimates are included. Full agent orchestration, the first-run wizard, completed voice interaction, PC operation and native desktop packaging are still in development. The PC scan does not read personal documents, passwords or browser cookies.
