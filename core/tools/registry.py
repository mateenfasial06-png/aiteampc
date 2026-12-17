"""Explicit, bounded tool registry. Model output never reaches host adapters directly."""
from __future__ import annotations

import json
import threading
from collections.abc import Callable
from typing import Any

from core.contracts import ToolRequest, ToolResult, utc_now
from core.permissions.approvals import ApprovalGate
from core.permissions.policy import PolicyEngine
from core.tools.execution_budget import budget_for, check_tool_deadline, tool_deadline
from core.tools.validation import MAX_RESULT_BYTES, has_tool_schema, validate_tool_arguments

ToolHandler = Callable[[dict[str, Any]], Any]

# These operations share Windows/UI or workspace state and must not overlap.
# Emergency stop and cancellation intentionally bypass this lock so they can
# interrupt an active operation rather than queue behind it.
_SERIALIZED_TOOLS = frozenset({"desktop", "browser", "filesystem", "terminal", "applications"})
_BYPASS_SERIALIZATION = frozenset({("system", "emergency_stop"), ("terminal", "cancel_command")})


class ToolRegistry:
    def __init__(self, policy: PolicyEngine, approvals: ApprovalGate | None = None) -> None:
        self.policy = policy
        self.approvals = approvals or ApprovalGate()
        self._handlers: dict[tuple[str, str], tuple[str, ToolHandler]] = {}
        self._execution_lock = threading.Lock()

    def register(self, tool_name: str, action: str, permission_profile: str, handler: ToolHandler) -> None:
        key = (tool_name, action)
        if key in self._handlers:
            raise ValueError(f"Tool action already registered: {tool_name}.{action}")
        # Every registered action must have an explicit fail-closed schema.
        if not has_tool_schema(tool_name, action):
            raise ValueError(f"Cannot register {tool_name}.{action}: no argument schema.")
        self._handlers[key] = (permission_profile, handler)

    def describe(self) -> list[dict[str, str]]:
        return [{"tool": tool, "action": action, "permission_profile": profile}
                for (tool, action), (profile, _) in sorted(self._handlers.items())]

    @staticmethod
    def _failure(request: ToolRequest, message: str, started_at: str | None = None) -> ToolResult:
        return ToolResult(False, request.tool_name, request.action, error=message[:1000],
                          started_at=started_at or utc_now(), finished_at=utc_now())

    def execute(self, request: ToolRequest) -> ToolResult:
        key = (request.tool_name, request.action)
        entry = self._handlers.get(key)
        if entry is None:
            return self._failure(request, "Tool action is not registered.")
        profile, handler = entry

        # Identity and profile checks happen before argument validation or approval.
        decision = self.policy.evaluate(request.agent_id, profile, request.action)
        if not decision.allowed and not decision.requires_approval:
            return self._failure(request, decision.reason or "Tool action denied.")

        try:
            validated_arguments = validate_tool_arguments(
                request.tool_name, request.action, request.arguments
            )
        except (TypeError, ValueError) as exc:
            return self._failure(request, f"Invalid tool arguments: {exc}")

        if decision.requires_approval and not self.approvals.consume(request.approval_id, request):
            return self._failure(
                request, "A fresh, matching, single-use user approval is required."
            )
        if decision.requires_approval:
            decision = self.policy.evaluate(request.agent_id, profile, request.action, approved=True)
            if not decision.allowed:
                return self._failure(request, decision.reason or "Approved action denied.")

        serialized = request.tool_name in _SERIALIZED_TOOLS and key not in _BYPASS_SERIALIZATION
        if serialized and not self._execution_lock.acquire(timeout=5):
            return self._failure(request, "Another local tool operation is active; retry after it finishes.")

        started_at = utc_now()
        try:
            with tool_deadline(budget_for(request.tool_name)):
                check_tool_deadline()
                output = handler(validated_arguments)
                check_tool_deadline()
            # Tool outputs must be finite JSON data and remain below the IPC/API cap.
            try:
                encoded = json.dumps(
                    output, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                ).encode("utf-8")
            except (TypeError, ValueError, OverflowError) as exc:
                return self._failure(request, "Tool returned a non-JSON or non-finite result.", started_at)
            if len(encoded) > MAX_RESULT_BYTES:
                return self._failure(request, "Tool result exceeds the 16 MB response safety limit.", started_at)
            try:
                normalized = json.loads(encoded)
            except (UnicodeDecodeError, json.JSONDecodeError):
                return self._failure(request, "Tool result could not be normalized as JSON.", started_at)
            return ToolResult(True, request.tool_name, request.action, output=normalized,
                              started_at=started_at, finished_at=utc_now())
        except Exception as exc:
            return self._failure(request, f"{type(exc).__name__}: {exc}", started_at)
        finally:
            if serialized:
                self._execution_lock.release()
