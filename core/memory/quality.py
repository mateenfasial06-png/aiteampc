"""Read-only memory quality signals. Suggestions never mutate stored memories."""
from __future__ import annotations

import re
from datetime import datetime, timezone

_LOW_CONFIDENCE = 0.5
_NEGATIVE = {"not", "never", "no", "avoid", "dont", "don't", "cannot", "can't", "stop"}
_POSITIVE = {"always", "prefer", "do", "use", "enable", "allow", "must"}
_STOP = {"about", "after", "also", "and", "are", "can", "could", "from", "have", "into",
         "make", "need", "our", "please", "that", "the", "their", "them", "then", "this",
         "those", "want", "what", "when", "where", "with", "would", "your", "you", "for",
         "how", "its", "use", "using"}


def _tokens(value: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9']{3,}", value.casefold())
            if word not in _STOP}


def _polarity(value: str) -> int:
    words = set(re.findall(r"[a-z']+", value.casefold()))
    return -1 if words & _NEGATIVE else (1 if words & _POSITIVE else 0)


def analyze_memory_quality(records: list[dict], *, now: datetime | None = None) -> dict:
    """Return bounded, explainable flags; never edits, merges, expires or deletes records."""
    moment = now or datetime.now(timezone.utc)
    issues: list[dict] = []
    active = []
    for record in records[:200]:
        content = str(record.get("content") or "").strip()
        if not content:
            continue
        memory_id = str(record.get("id") or "")
        base = {"memory_id": memory_id, "content_preview": content[:180],
                "category": str(record.get("category") or "fact")}
        expiry = record.get("expires_at")
        if expiry:
            try:
                parsed = datetime.fromisoformat(str(expiry).replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                if parsed <= moment:
                    issues.append({**base, "kind": "expired", "severity": "medium",
                                   "reason": "Expiry date has passed; this note is excluded from agent context."})
            except ValueError:
                issues.append({**base, "kind": "invalid_expiry", "severity": "low",
                               "reason": "Expiry metadata is not a valid ISO date."})
        confidence = record.get("confidence")
        if isinstance(confidence, (int, float)) and not isinstance(confidence, bool) and confidence < _LOW_CONFIDENCE:
            issues.append({**base, "kind": "low_confidence", "severity": "low",
                           "reason": f"Confidence is below {int(_LOW_CONFIDENCE * 100)}%; verify the source before relying on it."})
        active.append((record, base, _tokens(content)))

    for index, (left, left_base, left_tokens) in enumerate(active):
        if not left_tokens:
            continue
        for right, right_base, right_tokens in active[index + 1:]:
            if not right_tokens:
                continue
            union = left_tokens | right_tokens
            similarity = len(left_tokens & right_tokens) / len(union) if union else 0
            if similarity >= 0.88:
                issues.append({"kind": "possible_duplicate", "severity": "low",
                               "memory_ids": [left_base["memory_id"], right_base["memory_id"]],
                               "content_previews": [left_base["content_preview"], right_base["content_preview"]],
                               "reason": "These notes use nearly the same wording. Review manually; neither was merged."})
            elif similarity >= 0.55:
                a, b = _polarity(str(left.get("content") or "")), _polarity(str(right.get("content") or ""))
                if a and b and a != b:
                    issues.append({"kind": "possible_conflict", "severity": "medium",
                                   "memory_ids": [left_base["memory_id"], right_base["memory_id"]],
                                   "content_previews": [left_base["content_preview"], right_base["content_preview"]],
                                   "reason": "Similar topics contain opposing preference language. Confirm which note is current."})
    counts = {}
    for item in issues:
        counts[item["kind"]] = counts.get(item["kind"], 0) + 1
    return {"scanned": min(len(records), 200), "issue_count": len(issues),
            "counts": counts, "issues": issues[:100],
            "policy": "Read-only suggestions. No memory was changed, merged or deleted."}
