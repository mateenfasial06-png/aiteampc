from __future__ import annotations

from typing import Any

try:
    import psutil
except ImportError:
    psutil = None  # type: ignore[assignment]


def build_resource_status(scan: dict[str, Any] | None = None) -> dict[str, Any]:
    """Estimate conservative workload limits from live system resources.

    This is a scheduling estimate, not a hardware safety guarantee.
    """
    live = None
    if psutil is not None:
        try:
            vm = psutil.virtual_memory()
            live = {
                "total_bytes": int(vm.total),
                "available_bytes": int(vm.available),
                "used_percent": round(float(vm.percent), 1),
                "cpu_percent": round(float(psutil.cpu_percent(interval=0.1)), 1),
            }
        except (OSError, AttributeError):
            live = None

    memory = live or (scan or {}).get("memory")
    cpu = (scan or {}).get("cpu") or {}
    available = memory.get("available_bytes") if isinstance(memory, dict) else None
    total = memory.get("total_bytes") if isinstance(memory, dict) else None
    logical = cpu.get("logical_cores")

    # Keep a larger reserve on small machines; no RAM is assumed available if unknown.
    if isinstance(total, int) and total > 0:
        reserve = max(3 * 1024**3, int(total * 0.35))
    else:
        reserve = 3 * 1024**3

    if isinstance(available, int):
        usable = max(0, available - reserve)
        heavy = 1 if usable >= 3 * 1024**3 else 0
        medium = 1 if usable >= 2 * 1024**3 and (logical or 2) >= 4 else 0
        light = min(2, max(0, usable // (512 * 1024**2)))
        reason = "Calculated from current available RAM after a Windows reserve."
    else:
        usable = None
        heavy, medium, light = 0, 0, 1
        reason = "Memory telemetry unavailable; conservative fallback limits applied."

    cpu_percent = live.get("cpu_percent") if live else None
    if isinstance(cpu_percent, (int, float)) and cpu_percent >= 85:
        heavy, medium, light = 0, 0, min(light, 1)
        reason += " CPU load is high, so new work is restricted."

    return {
        "live_telemetry": live,
        "estimated_available_for_ai_bytes": usable,
        "reserved_for_os_bytes": reserve,
        "recommended_concurrency": {
            "heavy_local_inference": heavy,
            "medium_build_or_test": medium,
            "light_background_jobs": light,
        },
        "policy": "conservative_estimate",
        "automatic_process_termination": False,
        "temperature_guard": "unavailable_until_reliable_sensor_support",
        "reason": reason,
        "notice": "Estimates reduce overcommit risk but cannot guarantee hardware safety.",
    }
