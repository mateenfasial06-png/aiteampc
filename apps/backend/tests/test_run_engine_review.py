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


from app.run_engine import summarize_progress


def test_progress_summary_reports_completed_active_and_next_steps():
    steps = [
        {"id": "s1", "title": "Research", "agent_id": "ares", "step_index": 0, "status": "completed"},
        {"id": "s2", "title": "Analyze", "agent_id": "titan", "step_index": 1, "status": "running"},
        {"id": "s3", "title": "Review", "agent_id": "falcon", "step_index": 2, "status": "blocked"},
    ]
    progress = summarize_progress(steps)
    assert progress["completed_steps"] == 1
    assert progress["total_steps"] == 3
    assert progress["progress_percent"] == 33
    assert progress["active_step"]["id"] == "s2"
    assert progress["next_step"]["id"] == "s3"


def test_progress_summary_handles_empty_run():
    progress = summarize_progress([])
    assert progress == {
        "completed_steps": 0,
        "total_steps": 0,
        "progress_percent": 0,
        "active_step": None,
        "next_step": None,
    }


from app.run_engine import validate_dependency_chain


def test_dependency_chain_accepts_sequential_blocked_steps():
    validate_dependency_chain([
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "queued"},
        {"id": "s2", "step_index": 1, "depends_on_step_id": "s1", "status": "blocked"},
    ])


@pytest.mark.parametrize("steps", [
    [],
    [{"id": "s1", "step_index": 1, "depends_on_step_id": None, "status": "queued"}],
    [{"id": "s1", "step_index": 0, "depends_on_step_id": "s2", "status": "queued"}],
    [
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "queued"},
        {"id": "s2", "step_index": 1, "depends_on_step_id": None, "status": "blocked"},
    ],
    [
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "running"},
    ],
])
def test_dependency_chain_rejects_invalid_persisted_state(steps):
    with pytest.raises(RuntimeError):
        validate_dependency_chain(steps)


from urllib.error import HTTPError, URLError
from app.run_engine import is_retryable_provider_error


@pytest.mark.parametrize("error, expected", [
    (URLError("temporary network failure"), True),
    (TimeoutError("request timed out"), True),
    (ConnectionError("connection reset"), True),
    (HTTPError("https://provider.invalid", 429, "rate limited", {}, None), True),
    (HTTPError("https://provider.invalid", 503, "server error", {}, None), True),
    (HTTPError("https://provider.invalid", 401, "unauthorized", {}, None), False),
    (ValueError("missing API key"), False),
    (json.JSONDecodeError("bad json", "x", 0), False),
])
def test_provider_retry_policy_only_retries_transient_failures(error, expected):
    assert is_retryable_provider_error(error) is expected


from app.run_engine import validate_resumable_state


def test_resumable_state_accepts_completed_prefix_and_pending_chain():
    validate_resumable_state([
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "completed", "result": "Research done"},
        {"id": "s2", "step_index": 1, "depends_on_step_id": "s1", "status": "queued", "result": ""},
        {"id": "s3", "step_index": 2, "depends_on_step_id": "s2", "status": "blocked", "result": ""},
    ])


def test_resumable_state_accepts_review_only_recovery():
    validate_resumable_state([
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "completed", "result": "Done"},
    ])


@pytest.mark.parametrize("steps", [
    [{"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "failed", "result": ""}],
    [
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "queued", "result": ""},
        {"id": "s2", "step_index": 1, "depends_on_step_id": "s1", "status": "queued", "result": ""},
    ],
    [
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "completed", "result": ""},
    ],
    [
        {"id": "s1", "step_index": 0, "depends_on_step_id": None, "status": "blocked", "result": ""},
    ],
])
def test_resumable_state_rejects_corrupt_or_unsafe_step_states(steps):
    with pytest.raises(RuntimeError):
        validate_resumable_state(steps)


def test_resumable_state_rejects_a_step_with_exhausted_retry_budget():
    steps = [
        {"id": "s1", "step_index": 0, "depends_on_step_id": None,
         "status": "queued", "result": "", "attempts": 2},
    ]
    with pytest.raises(RuntimeError, match="no retry attempts remaining"):
        validate_resumable_state(steps)
