from __future__ import annotations

from core.contracts import ToolRequest
from core.permissions.approvals import ApprovalGate
from core.permissions.policy import PolicyEngine
from core.tools.registry import ToolRegistry


def active_policy() -> PolicyEngine:
    policy = PolicyEngine()
    policy.set_emergency_stop(False)
    return policy


def test_agent_cannot_borrow_another_agents_permission_profile() -> None:
    policy = active_policy()

    decision = policy.evaluate("maximus", "pc_operator", "capture_screen")

    assert not decision.allowed
    assert not decision.requires_approval
    assert "another agent" in decision.reason


def test_unknown_agent_is_denied() -> None:
    policy = active_policy()

    decision = policy.evaluate("unknown-agent", "system_security", "read_hardware_inventory")

    assert not decision.allowed
    assert "Unknown agent" in decision.reason


def test_registered_agent_can_use_its_own_allowlisted_read_action() -> None:
    policy = active_policy()

    decision = policy.evaluate("blaze", "pc_operator", "capture_screen")

    assert decision.allowed
    assert not decision.requires_approval


def test_emergency_stop_is_always_available_and_does_not_require_approval() -> None:
    policy = PolicyEngine()

    decision = policy.evaluate("untrusted-agent", "not-a-profile", "emergency_stop")

    assert decision.allowed
    assert not decision.requires_approval


def test_registry_requires_exact_single_use_approval_for_click() -> None:
    policy = active_policy()
    approvals = ApprovalGate()
    registry = ToolRegistry(policy, approvals)
    calls: list[dict] = []
    registry.register("desktop", "click", "pc_operator", lambda args: calls.append(args) or {"clicked": True})

    request = ToolRequest(
        tool_name="desktop",
        action="click",
        arguments={"x": 20, "y": 30},
        agent_id="blaze",
        task_id="task-1",
    )
    ticket = approvals.issue_after_user_confirmation(request)
    result = registry.execute(
        ToolRequest(
            tool_name="desktop",
            action="click",
            arguments={"x": 20, "y": 30},
            agent_id="blaze",
            task_id="task-1",
            approval_id=ticket,
        )
    )

    assert result.ok
    assert calls == [{"x": 20, "y": 30}]


def test_approval_cannot_be_reused_or_retargeted() -> None:
    policy = active_policy()
    approvals = ApprovalGate()
    registry = ToolRegistry(policy, approvals)
    calls: list[dict] = []
    registry.register("desktop", "click", "pc_operator", lambda args: calls.append(args) or {"clicked": True})

    original = ToolRequest(
        tool_name="desktop",
        action="click",
        arguments={"x": 20, "y": 30},
        agent_id="blaze",
        task_id="task-1",
    )
    ticket = approvals.issue_after_user_confirmation(original)
    changed_target = registry.execute(
        ToolRequest(
            tool_name="desktop",
            action="click",
            arguments={"x": 21, "y": 30},
            agent_id="blaze",
            task_id="task-1",
            approval_id=ticket,
        )
    )
    replay = registry.execute(
        ToolRequest(
            tool_name="desktop",
            action="click",
            arguments={"x": 20, "y": 30},
            agent_id="blaze",
            task_id="task-1",
            approval_id=ticket,
        )
    )

    assert not changed_target.ok
    assert not replay.ok
    assert calls == []



def test_emergency_stop_allows_only_allowlisted_read_only_inspection() -> None:
    policy = PolicyEngine()

    safe = policy.evaluate("blaze", "pc_operator", "capture_screen")
    proposal = policy.evaluate("axel", "developer", "propose_file_edit")
    cancellation = policy.evaluate("axel", "developer", "cancel_command")
    unsafe = policy.evaluate("blaze", "pc_operator", "click")

    assert safe.allowed
    assert proposal.allowed
    assert cancellation.allowed
    assert not unsafe.allowed
    assert "Emergency Stop" in unsafe.reason
