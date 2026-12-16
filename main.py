from __future__ import annotations

import hashlib
import os
import secrets
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
BACKEND_URL = "http://127.0.0.1:8000"
DASHBOARD_URL = "http://127.0.0.1:5500"
DATA_DIR = ROOT / "data"
LOG_DIR = DATA_DIR / "logs"
BOOTSTRAPPED = "AI_ARMY_BOOTSTRAPPED"


def say(message: str) -> None:
    print(f"\n[AI ARMY] {message}", flush=True)


def port_in_use(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def setup_environment() -> None:
    if sys.version_info < (3, 11):
        raise SystemExit("AI Army needs Python 3.11 or newer. Install Python 3.11+ and retry.")
    if os.environ.get(BOOTSTRAPPED) == "1":
        return

    python_exe = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python_exe.exists():
        say("Creating the private .venv environment.")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)

    if not REQUIREMENTS.is_file():
        raise SystemExit("requirements.txt is missing. Re-download the complete project ZIP.")

    fingerprint = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    marker = VENV / ".ai_army_requirements_sha256"
    if not marker.exists() or marker.read_text(encoding="utf-8").strip() != fingerprint:
        say("Installing the required AI Army packages into .venv.")
        answer = input("Continue with package installation? [Y/n]: ").strip().lower()
        if answer not in ("", "y", "yes"):
            raise SystemExit("Setup paused. Run python main.py again when ready.")
        subprocess.run([str(python_exe), "-m", "pip", "install", "--upgrade", "pip"], cwd=ROOT, check=True)
        subprocess.run([str(python_exe), "-m", "pip", "install", "-r", str(REQUIREMENTS)], cwd=ROOT, check=True)
        marker.write_text(fingerprint, encoding="utf-8")
    else:
        say("Dependencies are already installed.")

    env = os.environ.copy()
    env[BOOTSTRAPPED] = "1"
    os.execve(str(python_exe), [str(python_exe), str(Path(__file__).resolve()), *sys.argv[1:]], env)


def run_services() -> None:
    for port in (8000, 5500):
        if port_in_use(port):
            raise SystemExit(f"Port {port} is already in use. Close the other app and retry; AI Army will not stop unrelated processes.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "apps" / "backend")
    env["AI_ARMY_HOST"] = "127.0.0.1"
    env["AI_ARMY_PORT"] = "8000"
    session_token = secrets.token_urlsafe(32)
    env["AI_ARMY_SESSION_TOKEN"] = session_token
    env.pop("AI_ARMY_TEST_MODE", None)
    backend_log = (LOG_DIR / "backend.log").open("a", encoding="utf-8")
    dashboard_log = (LOG_DIR / "dashboard.log").open("a", encoding="utf-8")
    processes: list[subprocess.Popen] = []

    try:
        say("Starting the private local API.")
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=ROOT, env=env, stdout=backend_log, stderr=subprocess.STDOUT,
        ))
        say("Starting the dashboard.")
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "http.server", "5500", "--bind", "127.0.0.1",
             "--directory", str(ROOT / "apps" / "dashboard")],
            cwd=ROOT, env=env, stdout=dashboard_log, stderr=subprocess.STDOUT,
        ))

        deadline = time.monotonic() + 25
        healthy = False
        while time.monotonic() < deadline:
            if any(process.poll() is not None for process in processes):
                break
            try:
                with urlopen(BACKEND_URL + "/api/v1/health", timeout=1) as response:
                    healthy = response.status == 200
                if healthy and port_in_use(5500):
                    break
            except (OSError, URLError):
                time.sleep(0.4)

        if not healthy or any(process.poll() is not None for process in processes):
            raise RuntimeError("AI Army did not start. Check data/logs/backend.log and dashboard.log.")

        say("AI Army is ready. Opening the dashboard.")
        webbrowser.open(f"{DASHBOARD_URL}#ai-army-session={session_token}")
        print(f"\nDashboard: {DASHBOARD_URL}")
        print("Keep this terminal open. Press Ctrl+C to stop AI Army.")
        while all(process.poll() is None for process in processes):
            time.sleep(1)
        raise RuntimeError("A service stopped unexpectedly. Check the local logs.")
    except KeyboardInterrupt:
        say("Shutdown requested.")
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
        for process in reversed(processes):
            if process.poll() is None:
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
        backend_log.close()
        dashboard_log.close()
        say("AI Army stopped.")


if __name__ == "__main__":
    try:
        setup_environment()
        run_services()
    except subprocess.CalledProcessError as exc:
        print(f"\n[AI ARMY] Setup failed (exit code {exc.returncode}).", file=sys.stderr)
        raise SystemExit(exc.returncode)
    except Exception as exc:
        print(f"\n[AI ARMY] {exc}", file=sys.stderr)
        raise SystemExit(1)
