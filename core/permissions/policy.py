"""Fail-closed policy evaluation shared by every tool adapter."""
from __future__ import annotations
from pathlib import Path
from typing import Any
import yaml

from core.contracts import PermissionDecision

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY = ROOT / "config" / "permissions.yaml"


class PolicyEngine:
    def __init__(
        self,
        policy_path: Path | None = None,
        *,
        agent_profiles: dict[str, str] | None = None,
    ) -> None:
        self.policy_path = policy_path or DEFAULT_POLICY
        self.policy = self._load()
        # Empty/missing identity maps fail closed for all non-emergency actions.
        self.agent_profiles = dict(agent_profiles or {})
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

    def agent_context(self, agent_id: str) -> dict[str, Any]:
        """Return the canonical, read-only capability boundary for one agent."""
        if self.emergency_stop:
            raise PermissionError("Emergency Stop is active; delegated work is blocked.")
        profile_name = self.agent_profiles.get(agent_id)
        if not profile_name:
            raise PermissionError("Unknown agent identity; delegated work is blocked.")
        profile = self.policy.get("profiles", {}).get(profile_name)
        if not isinstance(profile, dict):
            raise PermissionError("Agent permission profile is missing or invalid.")
        allowed = profile.get("allow", [])
        denied = profile.get("deny", [])
        if (not isinstance(allowed, list) or not isinstance(denied, list)
                or any(not isinstance(item, str) for item in allowed + denied)):
            raise PermissionError("Agent permission profile has an invalid capability list.")
        return {
            "agent_id": agent_id,
            "permission_profile": profile_name,
            "allowed_actions": sorted(set(allowed)),
            "denied_actions": sorted(set(denied)),
            "execution_mode": "model_only",
            "tool_execution_enabled": False,
        }

    def authorize_delegated_work(self, agent_id: str) -> dict[str, Any]:
        """Fail-closed authorization for a FALCON-assigned specialist step."""
        return self.agent_context(agent_id)

    def authorize_owner_action(self, tool_name: str, action: str) -> bool:
        """Check the narrow owner-control allowlist, independent of agent profiles."""
        owner_actions = self.policy.get("owner_actions", {})
        if not isinstance(owner_actions, dict):
            return False
        actions = owner_actions.get(tool_name, [])
        return isinstance(actions, list) and all(isinstance(item, str) for item in actions) and action in actions

    def evaluate(self, agent_id: str, profile_name: str, action: str, *, approved: bool = False) -> PermissionDecision:
        if action == "emergency_stop":
            return PermissionDecision(True, reason="Emergency Stop is always permitted.")
        if self.emergency_stop:
            return PermissionDecision(False, reason="Emergency Stop is active.")
        assigned_profile = self.agent_profiles.get(agent_id)
        if assigned_profile is None:
            return PermissionDecision(False, reason="Agent identity is unknown or the canonical identity map is unavailable.")
        if assigned_profile != profile_name:
            return PermissionDecision(False, reason="Agent is not assigned to this permission profile.")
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
