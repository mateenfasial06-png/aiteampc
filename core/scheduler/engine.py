"""Durable scheduler rules and due-time calculations.

The scheduler only raises a confirmation-ready event. It never executes a plan,
sends a message, or performs an external action without a fresh owner decision.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ALLOWED_RECURRENCES = {"once", "daily", "weekly"}


@dataclass(slots=True)
class ScheduledTask:
    schedule_id: str
    task_text: str
    run_at: datetime
    enabled: bool = False
    requires_user_confirmation: bool = True


def validate_schedule(task: ScheduledTask) -> ScheduledTask:
    if not task.schedule_id or not task.task_text.strip():
        raise ValueError("Schedule ID and task text are required.")
    if task.enabled and task.run_at.tzinfo is None:
        raise ValueError("Enabled schedules must use an explicit timezone.")
    if task.enabled and not task.requires_user_confirmation:
        raise ValueError("External or consequential scheduled actions must require confirmation.")
    return task


def validate_schedule_input(task_text: str, run_at: str, timezone_name: str,
                            recurrence: str) -> tuple[datetime, str, str]:
    text = task_text.strip()
    if not text or len(text) > 4000:
        raise ValueError("Task text must contain 1-4000 characters.")
    if recurrence not in ALLOWED_RECURRENCES:
        raise ValueError("Unsupported recurrence.")
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("A valid IANA timezone is required.") from exc
    try:
        parsed = datetime.fromisoformat(run_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("run_at must be an ISO-8601 timestamp.") from exc
    if parsed.tzinfo is None:
        raise ValueError("run_at must include a timezone offset.")
    local = parsed.astimezone(zone)
    if local <= datetime.now(timezone.utc).astimezone(zone):
        raise ValueError("Scheduled time must be in the future.")
    return local, zone.key, text


def is_due(run_at: str, now: datetime | None = None) -> bool:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Current time must be timezone-aware.")
    scheduled = datetime.fromisoformat(run_at.replace("Z", "+00:00"))
    if scheduled.tzinfo is None:
        raise ValueError("Stored schedule time must include a timezone offset.")
    return scheduled.astimezone(timezone.utc) <= current.astimezone(timezone.utc)


def next_occurrence(run_at: str, recurrence: str, timezone_name: str,
                    now: datetime | None = None) -> str | None:
    if recurrence == "once":
        return None
    if recurrence not in ALLOWED_RECURRENCES:
        raise ValueError("Unsupported recurrence.")
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Stored schedule timezone is invalid.") from exc
    scheduled = datetime.fromisoformat(run_at.replace("Z", "+00:00"))
    if scheduled.tzinfo is None:
        raise ValueError("Stored schedule time must include a timezone offset.")
    local = scheduled.astimezone(zone)
    current = (now or datetime.now(timezone.utc)).astimezone(zone)
    delta = timedelta(days=1 if recurrence == "daily" else 7)
    # Skip missed occurrences after downtime while preserving the scheduled local wall-clock time.
    while local <= current:
        local = local + delta
    return local.isoformat()
