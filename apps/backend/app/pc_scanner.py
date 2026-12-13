from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import psutil
except ImportError:  # Keep the API importable before optional dependency installation.
    psutil = None  # type: ignore[assignment]


def _powershell_json(script: str, timeout: int = 8) -> Any:
    """Run a fixed, read-only PowerShell query. Never accept caller-supplied scripts."""
    if os.name != "nt":
        return None
    executable = shutil.which("powershell") or shutil.which("pwsh")
    if not executable:
        return None
    try:
        completed = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if completed.returncode != 0 or not completed.stdout.strip():
            return None
        return json.loads(completed.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return None


def _safe_round(value: Any, digits: int = 1) -> float | None:
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def _windows_inventory() -> dict[str, Any]:
    # Fixed CIM query; no personal directories, serial numbers, or installed-app data.
    script = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "$os=Get-CimInstance Win32_OperatingSystem | "
        "Select-Object Caption,Version,BuildNumber,OSArchitecture; "
        "$cpu=Get-CimInstance Win32_Processor | "
        "Select-Object -First 1 Name,NumberOfCores,NumberOfLogicalProcessors; "
        "$gpu=Get-CimInstance Win32_VideoController | "
        "Select-Object Name,AdapterRAM,DriverVersion; "
        "$drives=Get-CimInstance Win32_LogicalDisk -Filter \"DriveType=3\" | "
        "Select-Object DeviceID,Size,FreeSpace; "
        "[PSCustomObject]@{OS=$os;CPU=$cpu;GPU=@($gpu);Drives=@($drives)} | "
        "ConvertTo-Json -Depth 4 -Compress"
    )
    data = _powershell_json(script)
    return data if isinstance(data, dict) else {}


def scan_pc() -> dict[str, Any]:
    """Return a read-only, local hardware capability snapshot."""
    now = datetime.now(timezone.utc).isoformat()
    win = _windows_inventory() if os.name == "nt" else {}
    os_info = win.get("OS") or {}
    cpu_info = win.get("CPU") or {}

    memory = None
    cpu_percent = None
    drives: list[dict[str, Any]] = []
    if psutil is not None:
        vm = psutil.virtual_memory()
        memory = {
            "total_bytes": int(vm.total),
            "available_bytes": int(vm.available),
            "used_percent": _safe_round(vm.percent),
        }
        cpu_percent = _safe_round(psutil.cpu_percent(interval=0.25))
        for part in psutil.disk_partitions(all=False):
            # Report only fixed local drive capacity; never enumerate files.
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except (PermissionError, OSError):
                continue
            drives.append({
                "mount": part.device or part.mountpoint,
                "total_bytes": int(usage.total),
                "free_bytes": int(usage.free),
            })
    else:
        drives = [
            {
                "mount": item.get("DeviceID"),
                "total_bytes": int(item["Size"]) if item.get("Size") else None,
                "free_bytes": int(item["FreeSpace"]) if item.get("FreeSpace") else None,
            }
            for item in (win.get("Drives") or [])
        ]

    gpu_items = win.get("GPU") or []
    if isinstance(gpu_items, dict):
        gpu_items = [gpu_items]
    gpus = [
        {
            "name": item.get("Name"),
            "adapter_memory_bytes": int(item["AdapterRAM"]) if item.get("AdapterRAM") else None,
            "driver_version": item.get("DriverVersion"),
            "memory_note": "Windows AdapterRAM may be incomplete or inaccurate.",
        }
        for item in gpu_items
    ]

    battery = None
    if psutil is not None:
        try:
            item = psutil.sensors_battery()
            if item is not None:
                battery = {
                    "percent": _safe_round(item.percent),
                    "plugged_in": bool(item.power_plugged),
                }
        except (AttributeError, OSError):
            battery = None

    return {
        "scanned_at": now,
        "consent_scope": "read-only hardware and operating-system inventory",
        "network_upload": False,
        "personal_files_scanned": False,
        "stress_test_run": False,
        "system": {
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "python_version": sys.version.split()[0],
            "windows_caption": os_info.get("Caption"),
            "windows_version": os_info.get("Version") or platform.version(),
            "windows_build": os_info.get("BuildNumber"),
            "windows_architecture": os_info.get("OSArchitecture"),
        },
        "cpu": {
            "name": cpu_info.get("Name") or platform.processor() or None,
            "physical_cores": cpu_info.get("NumberOfCores"),
            "logical_cores": cpu_info.get("NumberOfLogicalProcessors") or (
                psutil.cpu_count(logical=True) if psutil else os.cpu_count()
            ),
            "current_utilization_percent": cpu_percent,
        },
        "memory": memory,
        "gpus": gpus,
        "storage": drives,
        "power": battery,
        "sensors": {
            "temperature_celsius": None,
            "note": "Not collected; reliable sensor telemetry is not guaranteed on Windows.",
        },
        "availability_notes": [
            "GPU memory values from Windows may be incomplete.",
            "Temperature telemetry is not collected in this first scanner version.",
            "A null field means unavailable, not zero.",
        ],
    }
