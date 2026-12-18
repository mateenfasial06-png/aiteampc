from __future__ import annotations

import json

import pytest

from app.run_engine import _parse_specialist_handoff


def test_specialist_handoff_accepts_complete_evidence_envelope():
    raw = json.dumps({
        "findings": ["Found two relevant facts."],
        "assumptions": [],
        "uncertainties": ["Current pricing was not verified."],
        "evidence_limits": ["No live web access in this execution."],
        "completion_note": "Analytical review complete.",
    })
    result = _parse_specialist_handoff(raw)
    assert result["findings"] == ["Found two relevant facts."]
    assert result["assumptions"] == []
    assert result["completion_note"] == "Analytical review complete."


@pytest.mark.parametrize("raw", [
    "plain text handoff",
    '{"findings":[],"assumptions":[],"uncertainties":[],"evidence_limits":[]}',
    '{"findings":"not a list","assumptions":[],"uncertainties":[],"evidence_limits":[],"completion_note":"ok"}',
    '{"findings":[""],"assumptions":[],"uncertainties":[],"evidence_limits":[],"completion_note":"ok"}',
    '{"findings":[],"assumptions":[],"uncertainties":[],"evidence_limits":[],"completion_note":""}',
])
def test_specialist_handoff_rejects_invalid_evidence_envelopes(raw):
    with pytest.raises(ValueError):
        _parse_specialist_handoff(raw)


def test_specialist_handoff_rejects_oversized_evidence_item():
    raw = json.dumps({
        "findings": ["x" * 1201],
        "assumptions": [],
        "uncertainties": [],
        "evidence_limits": [],
        "completion_note": "ok",
    })
    with pytest.raises(ValueError, match="findings"):
        _parse_specialist_handoff(raw)


def test_specialist_handoff_accepts_fenced_json():
    raw = """```json
{"findings":["A"],"assumptions":[],"uncertainties":[],"evidence_limits":[],"completion_note":"Done"}
```"""
    assert _parse_specialist_handoff(raw)["findings"] == ["A"]
