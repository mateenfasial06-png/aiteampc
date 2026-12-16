"""Minimal project context contract; filesystem enforcement remains in workspace adapter."""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class ProjectContext:
    project_id: str
    name: str
    root: Path
    assigned_agents: set[str] = field(default_factory=set)
    metadata: dict = field(default_factory=dict)

    def validate(self) -> "ProjectContext":
        if not self.project_id or not self.name or not self.root.is_absolute():
            raise ValueError("Project requires an ID, name and absolute selected workspace path.")
        return self
