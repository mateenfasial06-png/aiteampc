"""Fail-closed policy evaluation shared by every tool adapter."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from core.agents.catalog import load_catalog
from core.contracts import PermissionDecision

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY = ROOT / "config" / "permissions.yaml"
SAFE_DURING_EMERGENCY_STOP = frozenset({
    "capture_screen", "inspect_visible_window", "list_windows",
    "list_browser_windows", "capture_browser", "read_hardware_inventory",
    "read_resource_usage", "list_workspace", "read_workspace_file",
    "list_ai_army_processes", "inspect_process",
    # These create proposals or stop work; they do not execute a new external/destructive action.
    "propose_file_edit", "propose_restore", "propose_command", "cancel_command",
})


class PolicyEngine:
    def __init__(self, policy_path: Path | None = None) -> None:
        self.policy_path = policy_path or DEFAULT_POLICY
        self.policy = self._load()
        # Bind each agent to exactly one permission profile from the canonical
        # registry. A caller cannot impersonate ORION by selecting system_security.
        self.agent_profiles = {
            agent_id: str(profile.get("permissions_profile", ""))
            for agent_id, profile in load_catalog().items()
        }
        if len(self.agent_profiles) != 9 or any(not value for value in self.agent_profiles.values()):
            raise RuntimeError("Agent permission bindings are invalid; all tool actions must remain blocked.")
        self.emergency_stop = True

    def _load(self) -> dict[str, Any]:
        if not self.policy_path.exists():
            raise RuntimeError("Permission policy is missing; all tool actions must remain blocked.")
        with self.policy_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        if not isinstance(data, dict) or not isinstance(data.get("profiles"), dict):
            raise RuntimeError("Permission policy is invalid; all tool actions must remain blocked.")
        return data

    def set_emergency_stop(self, active: bool) -> None:
        self.emergency_stop = bool(active)

    def evaluate(self, agent_id: str, profile_name: str, action: str, *, approved: bool = False) -> PermissionDecision:
        if action == "emergency_stop":
            return PermissionDecision(True, reason="Emergency Stop is always permitted.")

        expected_profile = self.agent_profiles.get(agent_id)
        if expected_profile is None:
            return PermissionDecision(False, reason="Unknown agent; no tool permissions are assigned.")
        if profile_name != expected_profile:
            return PermissionDecision(False, reason="Agent cannot use another agent's permission profile.")
        if self.emergency_stop and action not in SAFE_DURING_EMERGENCY_STOP:
            return PermissionDecision(False, reason="Emergency Stop is active; only allowlisted inspection, proposal and cancellation actions are permitted.")

        defaults = self.policy.get("defaults", {})
        profile = self.policy["profiles"].get(profile_name)
        if not isinstance(profile, dict):
            return PermissionDecision(False, reason="Unknown permission profile.")
        if action in set(profile.get("deny", [])):
            return PermissionDecision(False, reason="Action is explicitly denied for this agent.")
        if action not in set(profile.get("allow", [])):
            return PermissionDecision(False, reason="Action is not allowlisted for this agent.")

        protected = action in set(self.policy.get("approval_required", []))
        external = defaults.get("external_actions") == "require_user_approval"
        destructive = defaults.get("destructive_actions") == "require_user_approval"
        if protected or (external and action.startswith(("send_", "publish_"))) or (destructive and action.startswith(("delete_", "overwrite_"))):
            if not approved:
                return PermissionDecision(False, requires_approval=True, reason="Explicit user approval is required.")
        return PermissionDecision(True, reason="Allowed by agent permission profile.")
