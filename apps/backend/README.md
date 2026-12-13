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

Open the interactive API documentation at http://127.0.0.1:8000/docs.

## API routes

- `GET /api/v1/health`
- `GET /api/v1/agents`
- `GET /api/v1/tasks`
- `POST /api/v1/tasks`
- `PATCH /api/v1/tasks/{task_id}`
- `DELETE /api/v1/tasks/{task_id}`
- `POST /api/v1/system/emergency-stop`

## Safety and limitations

- Binds to loopback only. Non-loopback host configuration is rejected.
- CORS is restricted to local development origins.
- Automation defaults to disabled and emergency stop defaults to active.
- The emergency-stop endpoint can activate the stop; this foundation does not expose an unauthenticated disable route.
- The API manages internal tasks only. It does not execute agent tools, send messages, access the PC, or connect to third-party services.
- The SQLite database is created under the configured local data directory and must not be committed.
- Authentication and an authenticated approval workflow are required before any non-local or external-action capability is added.

## Tests

```powershell
$env:PYTHONPATH = "apps\backend"
py -m pip install pytest httpx
py -m pytest apps\backend\tests -q
```
