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



def test_registry_rejects_unexpected_arguments_before_handler() -> None:
    policy = active_policy()
    registry = ToolRegistry(policy)
    calls: list[dict] = []
    registry.register("desktop", "click", "pc_operator", lambda args: calls.append(args))

    result = registry.execute(ToolRequest(
        tool_name="desktop", action="click",
        arguments={"x": 20, "y": 30, "shell": "not-allowed"},
        agent_id="blaze",
    ))

    assert not result.ok
    assert "Unexpected argument" in result.error
    assert calls == []


def test_registry_rejects_boolean_coordinates_and_non_allowlisted_keys() -> None:
    policy = active_policy()
    registry = ToolRegistry(policy)
    calls: list[dict] = []
    registry.register("desktop", "click", "pc_operator", lambda args: calls.append(args))

    result = registry.execute(ToolRequest(
        tool_name="desktop", action="click",
        arguments={"x": True, "y": 30},
        agent_id="blaze",
    ))

    assert not result.ok
    assert "integer" in result.error
    assert calls == []


def test_registry_rejects_unknown_action_schema_at_registration() -> None:
    policy = active_policy()
    registry = ToolRegistry(policy)

    try:
        registry.register("browser", "arbitrary_action", "pc_operator", lambda _: {})
    except ValueError as exc:
        assert "no argument schema" in str(exc)
    else:
        raise AssertionError("Unvalidated tool actions must not be registered.")


def test_registry_rejects_oversized_tool_results() -> None:
    policy = active_policy()
    registry = ToolRegistry(policy)
    registry.register("desktop", "capture_screen", "pc_operator", lambda _: {"payload": "x" * 16_000_001})

    result = registry.execute(ToolRequest(
        tool_name="desktop", action="capture_screen", arguments={}, agent_id="blaze"
    ))

    assert not result.ok
    assert "16 MB" in result.error
    assert result.output is None


def test_registry_rejects_non_public_or_non_https_navigation_urls() -> None:
    from core.tools.validation import validate_tool_arguments

    for url in ("http://example.com", "https://localhost", "https://127.0.0.1", "https://example.com:8443"):
        try:
            validate_tool_arguments("browser", "navigate_public_https", {"url": url})
        except ValueError:
            pass
        else:
            raise AssertionError(f"Unsafe URL was accepted: {url}")



def test_cooperative_tool_deadline_expires_and_scope_resets() -> None:
    import time

    from core.tools.execution_budget import check_tool_deadline, tool_deadline

    try:
        with tool_deadline(0.001):
            time.sleep(0.005)
            check_tool_deadline()
    except TimeoutError as exc:
        assert "deadline" in str(exc)
    else:
        raise AssertionError("Expired cooperative deadline must stop the adapter.")

    # A completed/expired scope must not leak its deadline into later work.
    check_tool_deadline()
