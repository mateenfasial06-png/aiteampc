"""Composition root for shared AI Army services."""
from __future__ import annotations
from dataclasses import dataclass

from core.agents.catalog import load_catalog
from core.events.bus import EventBus
from core.orchestration.router import load_routing_policy
from core.models.routing import load_model_routing
from core.permissions.policy import PolicyEngine
from core.runtime.manager import RuntimeManager
from core.tools.catalog import load_tool_catalog
from core.tools.registry import ToolRegistry
from core.tools.windows_adapter import register_windows_tools
from core.skills.registry import load_skill_packages


@dataclass(slots=True)
class CoreApplication:
    agents: dict
    routing: dict
    model_routing: dict
    skill_packages: dict
    declared_tools: dict
    policy: PolicyEngine
    events: EventBus
    runtime: RuntimeManager
    tools: ToolRegistry

    @classmethod
    def create(cls, *, max_workers: int = 1) -> "CoreApplication":
        agents = load_catalog()
        agent_profiles = {
            agent_id: profile["permissions_profile"]
            for agent_id, profile in agents.items()
        }
        policy = PolicyEngine(agent_profiles=agent_profiles)
        events = EventBus()
        runtime = RuntimeManager(max_workers=max_workers)
        registry = ToolRegistry(policy)
        register_windows_tools(registry, policy.authorize_delegated_work)
        return cls(
            agents=agents,
            routing=load_routing_policy(),
            model_routing=load_model_routing(),
            skill_packages=load_skill_packages(),
            declared_tools=load_tool_catalog(),
            policy=policy,
            events=events,
            runtime=runtime,
            tools=registry,
        )

    def authorize_agent_work(self, agent_id: str) -> dict:
        """Authorize a FALCON delegation against the canonical agent profile."""
        return self.policy.authorize_delegated_work(agent_id)

    def emergency_stop(self) -> dict[str, int]:
        self.policy.set_emergency_stop(True)
        result = self.runtime.emergency_stop()
        self.events.publish("system.emergency_stop", result)
        return result

    def reset_emergency_stop(self) -> None:
        """Reset core execution gates after the persistent owner reset."""
        self.runtime.reset_emergency_stop()
        self.policy.set_emergency_stop(False)
        self.events.publish("system.emergency_stop_reset", {"reset": True})

    def shutdown(self) -> None:
        self.emergency_stop()
        self.runtime.shutdown()
