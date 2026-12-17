"""Explicit tool registry. Tools are never exposed directly to model prompts."""
from __future__ import annotations
from collections.abc import Callable
from typing import Any
from core.contracts import ToolRequest, ToolResult, utc_now
from core.permissions.approvals import ApprovalGate
from core.permissions.policy import PolicyEngine

ToolHandler = Callable[[dict[str, Any]], Any]


class ToolRegistry:
    def __init__(self, policy: PolicyEngine, approvals: ApprovalGate | None = None) -> None:
        self.policy = policy
        self.approvals = approvals or ApprovalGate()
        self._handlers: dict[tuple[str, str], tuple[str, ToolHandler]] = {}

    def register(self, tool_name: str, action: str, permission_profile: str, handler: ToolHandler) -> None:
        key = (tool_name, action)
        if key in self._handlers:
            raise ValueError(f"Tool action already registered: {tool_name}.{action}")
        self._handlers[key] = (permission_profile, handler)

    def describe(self) -> list[dict[str, str]]:
        return [{"tool": tool, "action": action, "permission_profile": profile}
                for (tool, action), (profile, _) in sorted(self._handlers.items())]

    def execute_owner(
        self, tool_name: str, action: str, arguments: dict[str, Any], *,
        confirmed: bool, allow_during_emergency_stop: bool = False,
    ) -> Any:
        """Dispatch an authenticated local-owner action without impersonating an agent."""
        if confirmed is not True:
            raise PermissionError("An explicit local-owner action is required.")
        if allow_during_emergency_stop and (tool_name, action) != ("desktop", "disable"):
            raise PermissionError("Only desktop.disable may use the Emergency Stop safety exception.")
        emergency_safe_actions = {("terminal", "cancel_command"), ("orchestration", "cancel_run"), ("voice", "stop")}
        if self.policy.emergency_stop and not allow_during_emergency_stop and (tool_name, action) not in emergency_safe_actions:
            raise PermissionError("Emergency Stop is active.")
        if not self.policy.authorize_owner_action(tool_name, action):
            raise PermissionError("This owner action is not allowlisted.")
        entry = self._handlers.get((tool_name, action))
        if entry is None:
            raise LookupError(f"Tool action is not registered: {tool_name}.{action}")
        _profile, handler = entry
        return handler(arguments)

    def execute(self, request: ToolRequest) -> ToolResult:
        key = (request.tool_name, request.action)
        entry = self._handlers.get(key)
        if entry is None:
            return ToolResult(False, request.tool_name, request.action, error="Tool action is not registered.")
        profile, handler = entry
        decision = self.policy.evaluate(request.agent_id, profile, request.action)
        if decision.requires_approval and not self.approvals.consume(request.approval_id, request):
            return ToolResult(False, request.tool_name, request.action, error="A fresh, matching, single-use user approval is required.")
        if not decision.allowed and not decision.requires_approval:
            return ToolResult(False, request.tool_name, request.action, error=decision.reason)
        if decision.requires_approval:
            decision = self.policy.evaluate(request.agent_id, profile, request.action, approved=True)
            if not decision.allowed:
                return ToolResult(False, request.tool_name, request.action, error=decision.reason)
        started_at = utc_now()
        try:
            output = handler(request.arguments)
            return ToolResult(True, request.tool_name, request.action, output=output,
                              started_at=started_at, finished_at=utc_now())
        except Exception as exc:
            return ToolResult(False, request.tool_name, request.action,
                              error=f"{type(exc).__name__}: {exc}",
                              started_at=started_at, finished_at=utc_now())
