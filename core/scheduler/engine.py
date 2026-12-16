"""Safe schedule definitions. This module does not start background jobs by itself."""
from dataclasses import dataclass
from datetime import datetime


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
