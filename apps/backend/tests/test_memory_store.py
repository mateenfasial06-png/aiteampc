from __future__ import annotations

from app.database import get_connection, initialize_database
from core.memory import store as memory_store_module
from core.memory.store import MemoryStore


def test_memory_provenance_revision_history_and_expiry(tmp_path, monkeypatch):
    database = tmp_path / "memory-center.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(memory_store_module, "get_connection", lambda: get_connection(path=database))
    store = MemoryStore()

    created = store.create(
        scope="team_shared",
        content="Original approved note.",
        actor_agent_id="user",
        category="fact",
        source_type="document",
        source_ref="reference-42",
        confidence=0.82,
        expires_at="2099-01-01T00:00:00+00:00",
        sensitivity="normal",
    )
    assert created["source_type"] == "document"
    assert created["source_ref"] == "reference-42"
    assert created["confidence"] == 0.82

    updated = store.update(
        created["id"],
        "Revised approved note.",
        actor_agent_id="user",
        confidence=0.95,
        expires_at="",
        source_ref="reference-43",
    )
    history = store.history(created["id"])

    assert updated["version"] == 2
    assert updated["expires_at"] is None
    assert updated["source_ref"] == "reference-43"
    assert [item["version"] for item in history] == [2, 1]
    assert history[0]["content"] == "Revised approved note."
    assert history[1]["content"] == "Original approved note."


def test_expired_memory_is_retained_for_owner_but_excluded_when_requested(tmp_path, monkeypatch):
    database = tmp_path / "memory-expiry.sqlite3"
    initialize_database(database)
    monkeypatch.setattr(memory_store_module, "get_connection", lambda: get_connection(path=database))
    store = MemoryStore()
    item = store.create(
        scope="team_shared",
        content="This note has expired.",
        actor_agent_id="user",
        expires_at="2000-01-01T00:00:00+00:00",
    )

    assert any(row["id"] == item["id"] for row in store.list_for_agent("user", include_expired=True))
    assert all(row["id"] != item["id"] for row in store.list_for_agent("user", include_expired=False))
