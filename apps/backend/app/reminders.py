from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4
from typing import Any

from .database import get_connection

def _parse_due(value: str) -> datetime:
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("due_at must be an ISO-8601 datetime with timezone.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("due_at must be a valid ISO-8601 datetime.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("due_at must include a timezone offset.")
    return parsed.astimezone(timezone.utc)

def create_reminder(title: str, due_at: str, recurrence: str = "none") -> dict[str, Any]:
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 180:
        raise ValueError("Reminder title must contain 1-180 characters.")
    if recurrence not in {"none", "daily", "weekly"}:
        raise ValueError("recurrence must be none, daily or weekly.")
    due = _parse_due(due_at)
    now = datetime.now(timezone.utc).isoformat()
    item = {
        "id": str(uuid4()), "title": title.strip(), "due_at": due.isoformat(),
        "recurrence": recurrence, "status": "active", "last_notified_at": "",
        "created_at": now, "updated_at": now,
    }
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO reminders
               (id,title,due_at,recurrence,status,last_notified_at,created_at,updated_at)
               VALUES (:id,:title,:due_at,:recurrence,:status,:last_notified_at,:created_at,:updated_at)""",
            item,
        )
    return item

def list_reminders(include_completed: bool = False) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM reminders " + ("" if include_completed else "WHERE status='active' ") + "ORDER BY due_at ASC LIMIT 200"
        ).fetchall()
    return [dict(row) for row in rows]

def due_reminders() -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT * FROM reminders
               WHERE status='active' AND due_at<=?
                 AND (last_notified_at='' OR last_notified_at<due_at)
               ORDER BY due_at ASC LIMIT 50""", (now,)
        ).fetchall()
    return [dict(row) for row in rows]

def mark_reminder_notified(reminder_id: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM reminders WHERE id=?", (reminder_id,)).fetchone()
        if not row:
            raise ValueError("Reminder not found.")
        if row["status"] != "active":
            raise ValueError("Only active reminders can be notified.")
        if row["recurrence"] == "none":
            connection.execute("UPDATE reminders SET status='completed', last_notified_at=?, updated_at=? WHERE id=?", (now, now, reminder_id))
        else:
            current = _parse_due(row["due_at"])
            from datetime import timedelta
            delta = timedelta(days=1 if row["recurrence"] == "daily" else 7)
            next_due = current
            while next_due <= datetime.now(timezone.utc):
                next_due += delta
            connection.execute("UPDATE reminders SET due_at=?, last_notified_at=?, updated_at=? WHERE id=?", (next_due.isoformat(), now, now, reminder_id))
        updated = connection.execute("SELECT * FROM reminders WHERE id=?", (reminder_id,)).fetchone()
    return dict(updated)

def delete_reminder(reminder_id: str) -> None:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))
    if cursor.rowcount == 0:
        raise ValueError("Reminder not found.")
