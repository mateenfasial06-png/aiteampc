from __future__ import annotations

import json

import pytest

from app.run_engine import _parse_completion_review


def test_completion_review_accepts_complete_verdict():
    result = _parse_completion_review(json.dumps({
        "verdict": "complete",
        "summary": "All requested analysis is covered.",
        "gaps": [],
    }))
    assert result["verdict"] == "complete"
    assert result["gaps"] == []


def test_completion_review_accepts_needs_attention_with_gaps():
    result = _parse_completion_review(json.dumps({
        "verdict": "needs_attention",
        "summary": "Some evidence is missing.",
        "gaps": ["Verify the source data."],
    }))
    assert result["verdict"] == "needs_attention"
    assert result["gaps"] == ["Verify the source data."]


def test_completion_review_accepts_json_code_fence():
    raw = ' ```json\n{"verdict":"complete","summary":"Reviewed.","gaps":[]}\n``` '
    assert _parse_completion_review(raw)["verdict"] == "complete"


@pytest.mark.parametrize("payload", [
    {"verdict": "complete", "summary": "Done", "gaps": ["unresolved"]},
    {"verdict": "needs_attention", "summary": "Missing", "gaps": []},
    {"verdict": "unknown", "summary": "Done", "gaps": []},
    {"verdict": "complete", "summary": "", "gaps": []},
    {"verdict": "complete", "summary": "Done", "gaps": [], "extra": True},
    {"verdict": "needs_attention", "summary": "Missing", "gaps": ["x" * 301]},
])
def test_completion_review_rejects_inconsistent_or_oversized_output(payload):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        _parse_completion_review(json.dumps(payload))
