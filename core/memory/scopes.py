"""Memory scope rules; storage adapters remain local and permission checked."""
from enum import StrEnum


class MemoryScope(StrEnum):
    USER = "user"
    AGENT_PRIVATE = "agent_private"
    TEAM_SHARED = "team_shared"
    PROJECT = "project"
    KNOWLEDGE = "knowledge"


SCOPE_ACCESS = {
    MemoryScope.USER: {"maximus", "falcon"},
    MemoryScope.AGENT_PRIVATE: {"owner_agent_only"},
    MemoryScope.TEAM_SHARED: {"all_registered_agents"},
    MemoryScope.PROJECT: {"assigned_project_agents"},
    MemoryScope.KNOWLEDGE: {"all_registered_agents"},
}
