from __future__ import annotations

import hashlib
import os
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
VOICE_REQUIREMENTS = ROOT / "requirements-voice.txt"
BACKEND_URL = "http://127.0.0.1:8000"
DASHBOARD_URL = "http://127.0.0.1:5500"
DATA_DIR = ROOT / "data"
LOG_DIR = DATA_DIR / "logs"
BOOTSTRAPPED = "AI_ARMY_BOOTSTRAPPED"


def say(message: str) -> None:
    print(f"\n[AI ARMY] {message}", flush=True)


def wait_for_port(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_python() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit("AI Army needs Python 3.10 or newer. Install Python 3.11+ and retry.")


def bootstrap_virtual_environment() -> None:
    """Create an isolated project environment, then re-run inside it."""
    if os.environ.get(BOOTSTRAPPED) == "1":
        return

    python_exe = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python_exe.exists():
        say("First launch: creating the project-only Python environment (.venv).")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)

    if not REQUIREMENTS.is_file() or not VOICE_REQUIREMENTS.is_file():
        raise SystemExit("Required dependency files are missing. Re-download the complete GitHub project ZIP.")

    requirements_hash = hashlib.sha256(
        REQUIREMENTS.read_bytes() + b"\\0" + VOICE_REQUIREMENTS.read_bytes()
    ).hexdigest()
    marker = VENV / ".ai_army_requirements_sha256"
    if marker.exists() and marker.read_text(encoding="utf-8").strip() == requirements_hash:
        say("Project dependencies are already installed.")
    else:
        say("First setup or dependency changes detected.")
        answer = input("Install the pinned AI Army packages in .venv? [Y/n]: ").strip().lower()
        if answer not in ("", "y", "yes"):
            raise SystemExit("Setup paused. Run python main.py again and approve package installation.")

        subprocess.run(
            [str(python_exe), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
            cwd=ROOT, check=True,
        )
        say("Installing voice input modules (speech recognition dependencies).")
        subprocess.run(
            [str(python_exe), "-m", "pip", "install", "-r", str(VOICE_REQUIREMENTS)],
            cwd=ROOT, check=True,
        )
        marker.write_text(requirements_hash, encoding="utf-8")

    env = os.environ.copy()
    env[BOOTSTRAPPED] = "1"
    say("Starting AI Army with its isolated Python environment.")
    os.execve(
        str(python_exe),
        [str(python_exe), str(Path(__file__).resolve()), *sys.argv[1:]],
        env,
    )


def open_local_services() -> None:
    for port in (8000, 5500):
        if wait_for_port("127.0.0.1", port):
            raise SystemExit(
                f"Port {port} is already in use. Close the other app and retry. "
                "AI Army will not stop an unrelated process."
            )

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "apps" / "backend")
    env["AI_ARMY_HOST"] = "127.0.0.1"
    env["AI_ARMY_PORT"] = "8000"

    backend_log = (LOG_DIR / "backend.log").open("a", encoding="utf-8")
    dashboard_log = (LOG_DIR / "dashboard.log").open("a", encoding="utf-8")
    processes: list[subprocess.Popen] = []

    try:
        say("Starting local API (127.0.0.1 only).")
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=ROOT, env=env, stdout=backend_log, stderr=subprocess.STDOUT,
        ))
        say("Starting dashboard.")
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "http.server", "5500", "--bind", "127.0.0.1",
             "--directory", str(ROOT / "apps" / "dashboard")],
            cwd=ROOT, env=env, stdout=dashboard_log, stderr=subprocess.STDOUT,
        ))

        say("Waiting for local services.")
        deadline = time.monotonic() + 25
        healthy = False
        while time.monotonic() < deadline:
            if any(process.poll() is not None for process in processes):
                break
            try:
                with urlopen(BACKEND_URL + "/api/v1/health", timeout=1) as response:
                    healthy = response.status == 200
                if healthy and wait_for_port("127.0.0.1", 5500):
                    break
            except (OSError, URLError):
                time.sleep(0.4)

        if not healthy or any(process.poll() is not None for process in processes):
            raise RuntimeError("AI Army failed to start. Check data/logs/backend.log and dashboard.log.")

        say("AI Army is running locally. Opening the dashboard.")
        webbrowser.open(DASHBOARD_URL)
        print("\nDashboard: " + DASHBOARD_URL)
        print("API health: " + BACKEND_URL + "/api/v1/health")
        print("Logs: " + str(LOG_DIR))
        print("\nKeep this terminal open. Press Ctrl+C to stop both local services.")

        while all(process.poll() is None for process in processes):
            time.sleep(1)
        raise RuntimeError("A local service stopped unexpectedly. Check the log files.")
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
        say("AI Army local services stopped.")


def main() -> None:
    ensure_python()
    bootstrap_virtual_environment()
    if "--setup-only" in sys.argv:
        say("Core and voice dependencies are installed. Run main.py again to launch AI Army.")
        return
    open_local_services()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(f"\n[AI ARMY] Setup command failed (exit code {exc.returncode}).", file=sys.stderr)
        raise SystemExit(exc.returncode)
    except Exception as exc:
        print(f"\n[AI ARMY] {exc}", file=sys.stderr)
        raise SystemExit(1)
