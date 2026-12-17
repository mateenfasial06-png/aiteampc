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

from core.tools.execution_budget import check_tool_deadline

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


def _as_inventory_items(value: Any) -> list[dict[str, Any]]:
    """Normalize CIM singleton/list/null values without trusting unexpected shapes."""
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _safe_round(value: Any, digits: int = 1) -> float | None:
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def _windows_inventory() -> dict[str, Any]:
    # Fixed CIM query; no personal directories, serial numbers, or file contents.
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
        "$audio=Get-CimInstance Win32_SoundDevice | Select-Object Name,Status; "
        "$displays=Get-CimInstance Win32_DesktopMonitor | Select-Object Name,ScreenHeight,ScreenWidth,Status; "
        "[PSCustomObject]@{OS=$os;CPU=$cpu;GPU=@($gpu);Drives=@($drives);AudioDevices=@($audio);Displays=@($displays)} | "
        "ConvertTo-Json -Depth 4 -Compress"
    )
    data = _powershell_json(script)
    return data if isinstance(data, dict) else {}


def _installed_software_inventory(limit: int = 500) -> list[dict[str, str | None]]:
    """Read standard Windows uninstall entries only; never read install paths or file contents."""
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []
    locations = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    found: dict[str, dict[str, str | None]] = {}
    for root, path in locations:
        check_tool_deadline()
        try:
            with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as parent:
                count = winreg.QueryInfoKey(parent)[0]
                for index in range(min(count, limit * 2)):
                    check_tool_deadline()
                    try:
                        child_name = winreg.EnumKey(parent, index)
                        with winreg.OpenKey(parent, child_name, 0, winreg.KEY_READ) as child:
                            def value(name: str) -> str | None:
                                try:
                                    return str(winreg.QueryValueEx(child, name)[0]).strip() or None
                                except OSError:
                                    return None
                            name = value("DisplayName")
                            if not name or value("SystemComponent") == "1":
                                continue
                            found[name.casefold()] = {
                                "name": name[:240],
                                "version": (value("DisplayVersion") or "")[:80] or None,
                                "publisher": (value("Publisher") or "")[:180] or None,
                            }
                    except OSError:
                        continue
        except OSError:
            continue
    return sorted(found.values(), key=lambda item: (item["name"] or "").casefold())[:limit]


def scan_pc() -> dict[str, Any]:
    """Return a read-only, local hardware capability snapshot."""
    check_tool_deadline()
    now = datetime.now(timezone.utc).isoformat()
    win = _windows_inventory() if os.name == "nt" else {}
    os_info = win.get("OS") or {}
    cpu_info = win.get("CPU") or {}
    software = _installed_software_inventory()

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
            check_tool_deadline()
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

    gpu_items = _as_inventory_items(win.get("GPU"))
    audio_items = _as_inventory_items(win.get("AudioDevices"))
    display_items = _as_inventory_items(win.get("Displays"))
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
        "consent_scope": "read-only hardware, operating-system and installed-software inventory",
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
        "audio_devices": [
            {"name": item.get("Name"), "status": item.get("Status")}
            for item in audio_items if isinstance(item, dict)
        ],
        "displays": [
            {
                "name": item.get("Name"),
                "width": int(item["ScreenWidth"]) if item.get("ScreenWidth") else None,
                "height": int(item["ScreenHeight"]) if item.get("ScreenHeight") else None,
                "status": item.get("Status"),
            }
            for item in display_items if isinstance(item, dict)
        ],
        "storage": drives,
        "software_inventory": {
            "source": "Windows uninstall registry entries",
            "complete": False,
            "count": len(software),
            "limit": 500,
            "items": software,
            "note": "Portable or per-user applications may not be registered by Windows.",
        },
        "power": battery,
        "sensors": {
            "temperature_celsius": None,
            "note": "Not collected; reliable sensor telemetry is not guaranteed on Windows.",
        },
        "availability_notes": [
            "GPU memory values from Windows may be incomplete.",
            "Installed-software inventory uses Windows uninstall registry entries and may omit portable apps.",
            "Temperature telemetry is not collected in this first scanner version.",
            "Audio and display inventory depends on Windows CIM availability and may be empty.",
            "A null field means unavailable, not zero.",
        ],
    }
