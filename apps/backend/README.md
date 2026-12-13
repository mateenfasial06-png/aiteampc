# AI Army Backend

A local-only FastAPI foundation for agent profiles, internal task management, SQLite persistence, health checks, and a fail-closed emergency-stop state.

## Requirements

- Python 3.11 or newer recommended.
- Windows PowerShell or another terminal.
- No local language model is required for this API milestone.

## Run on Windows

From the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r apps\backend\requirements.txt
$env:PYTHONPATH = "apps\backend"
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open the interactive API documentation at http://127.0.0.1:8000/docs.\n\nIn a second PowerShell window, serve the dashboard frontend:\n\n\`\`\`powershell\npy -3 -m http.server 5500 --directory apps\\dashboard\n\`\`\`\n\nThen open http://127.0.0.1:5500. The dashboard will attempt to connect to the local API and will fall back to browser-session demo tasks if the API is unavailable.

## API routes

- `GET /api/v1/health`
- `GET /api/v1/agents`
- `GET /api/v1/tasks`
- `POST /api/v1/tasks`
- `PATCH /api/v1/tasks/{task_id}`
- `DELETE /api/v1/tasks/{task_id}`
- `POST /api/v1/system/pc-scan` (user-triggered, read-only local inventory; saves `data/pc_scan_latest.json`)
- `GET /api/v1/system/resources` (live telemetry and conservative workload estimates)
- `POST /api/v1/system/emergency-stop`

## Safety and limitations

- Binds to loopback only. Non-loopback host configuration is rejected.
- CORS is restricted to local development origins.
- Automation defaults to disabled and emergency stop defaults to active.
- The emergency-stop endpoint can activate the stop; this foundation does not expose an unauthenticated disable route.
- The PC scanner reads hardware/OS inventory only when explicitly triggered from the local dashboard. It does not inspect personal files or upload the report.
- Resource recommendations are conservative estimates, not a hardware safety guarantee. Temperature telemetry is not available in this first version.
- The API does not execute agent tools, send messages, or connect to third-party services.
- The SQLite database is created under the configured local data directory and must not be committed.
- Authentication and an authenticated approval workflow are required before any non-local or external-action capability is added.

## Tests

```powershell
$env:PYTHONPATH = "apps\backend"
py -m pip install pytest httpx
py -m pytest apps\backend\tests -q
```
