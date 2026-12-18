from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from apps.backend.app import reminders
from apps.backend.app.database import get_connection, initialize_database


@pytest.fixture
def reminder_db(tmp_path, monkeypatch):
    path = tmp_path / "reminders.sqlite3"
    initialize_database(path)
    monkeypatch.setattr(reminders, "get_connection", lambda: get_connection(path))
    return path


def test_reminder_requires_timezone_aware_iso_datetime():
    with pytest.raises(ValueError):
        reminders._parse_due("2026-12-18T09:30:00")
    with pytest.raises(ValueError):
        reminders._parse_due("not-a-date")


def test_create_and_list_reminder(reminder_db):
    due = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    item = reminders.create_reminder("Review AI Army", due, "none")
    rows = reminders.list_reminders()
    assert len(rows) == 1
    assert rows[0]["id"] == item["id"]
    assert rows[0]["title"] == "Review AI Army"
    assert rows[0]["status"] == "active"


def test_one_time_reminder_completes_after_notification(reminder_db):
    due = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    item = reminders.create_reminder("One time", due)
    assert [row["id"] for row in reminders.due_reminders()] == [item["id"]]
    updated = reminders.mark_reminder_notified(item["id"])
    assert updated["status"] == "completed"
    assert reminders.due_reminders() == []


@pytest.mark.parametrize("recurrence", ["daily", "weekly"])
def test_recurring_reminder_moves_to_next_due_time(reminder_db, recurrence):
    due = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    item = reminders.create_reminder("Repeat", due, recurrence)
    updated = reminders.mark_reminder_notified(item["id"])
    assert updated["status"] == "active"
    assert datetime.fromisoformat(updated["due_at"]) > datetime.now(timezone.utc)
    assert reminders.due_reminders() == []


@pytest.mark.parametrize("title,recurrence", [
    ("", "none"),
    ("x" * 181, "none"),
    ("Valid", "hourly"),
])
def test_reminder_rejects_invalid_fields(title, recurrence):
    due = datetime.now(timezone.utc).isoformat()
    with pytest.raises(ValueError):
        reminders.create_reminder(title, due, recurrence)
