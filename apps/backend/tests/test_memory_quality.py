from datetime import datetime, timezone

from core.memory.quality import analyze_memory_quality


def test_quality_flags_expired_and_low_confidence_without_changing_records():
    records = [
        {"id": "old", "content": "Use concise reports for project updates.",
         "category": "preference", "confidence": 0.2,
         "expires_at": "2026-01-01T00:00:00+00:00"},
    ]
    before = [dict(item) for item in records]

    result = analyze_memory_quality(records, now=datetime(2026, 12, 18, tzinfo=timezone.utc))

    assert result["counts"]["expired"] == 1
    assert result["counts"]["low_confidence"] == 1
    assert records == before
    assert "No memory was changed" in result["policy"]


def test_quality_flags_near_duplicate_notes_for_manual_review():
    records = [
        {"id": "a", "content": "I prefer concise stepwise project status reports.",
         "category": "preference"},
        {"id": "b", "content": "I prefer concise stepwise project status reports.",
         "category": "preference"},
    ]

    result = analyze_memory_quality(records)

    assert result["counts"]["possible_duplicate"] == 1
    assert result["issues"][0]["memory_ids"] == ["a", "b"]


def test_quality_flags_possible_opposing_preferences_not_a_confirmed_conflict():
    records = [
        {"id": "a", "content": "Always use concise stepwise project status reports.",
         "category": "preference"},
        {"id": "b", "content": "Do not use concise stepwise project status reports.",
         "category": "preference"},
    ]

    result = analyze_memory_quality(records)

    assert result["counts"]["possible_conflict"] == 1
    assert "Confirm which note is current" in result["issues"][0]["reason"]


def test_unrelated_notes_are_not_marked_as_conflicting():
    records = [
        {"id": "a", "content": "Always use concise project status reports."},
        {"id": "b", "content": "Never publish public social media posts automatically."},
    ]

    result = analyze_memory_quality(records)

    assert result["issue_count"] == 0


def test_quality_scan_is_bounded_and_handles_invalid_expiry():
    records = [
        {"id": "bad-date", "content": "Review this source.", "expires_at": "not-a-date"}
    ] + [{"id": str(i), "content": f"Distinct memory record number {i}"} for i in range(205)]

    result = analyze_memory_quality(records)

    assert result["scanned"] == 200
    assert result["counts"]["invalid_expiry"] == 1
    assert len(result["issues"]) <= 100
