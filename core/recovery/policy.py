"""Recovery never silently replays desktop/browser or external side effects."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RecoveryDecision:
    action: str
    reason: str
    requires_user_review: bool = True


def decide_restart_recovery(kind: str, state: str) -> RecoveryDecision:
    if state in {"completed", "failed", "cancelled", "rejected"}:
        return RecoveryDecision("leave_unchanged", "Task is already terminal.", False)
    if kind in {"desktop", "browser", "external_message", "publish", "purchase", "account_change"}:
        return RecoveryDecision("pause_for_review", "Do not replay an action that may have side effects.")
    if kind in {"research", "draft", "analysis"}:
        return RecoveryDecision("mark_interrupted", "Restarted work requires an explicit user decision.")
    return RecoveryDecision("pause_for_review", "Unknown work type fails closed.")
