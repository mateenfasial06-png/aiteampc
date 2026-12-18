from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


TaskStatus = Literal["queued", "completed"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    agent_id: str = Field(min_length=2, max_length=40)


class TaskUpdate(BaseModel):
    status: TaskStatus


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    agent_id: str
    status: TaskStatus
    created_at: datetime
    updated_at: datetime


class AgentRead(BaseModel):
    id: str
    name: str
    role: str
    accent: str
    permissions_profile: str
    identity: str = "male_persona"
    persona: str = ""
    voice_preference: str = "male_sounding_if_available"
    skills: list[str] = Field(default_factory=list)


class HealthRead(BaseModel):
    status: Literal["ok"]
    service: str
    database: Literal["connected"]
    automation_enabled: bool
    emergency_stop: bool


MemoryCategory = Literal["preference", "project", "goal", "fact"]


class MemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    category: MemoryCategory = "fact"
    agent_id: str = Field(default="all", min_length=2, max_length=40)


class MemoryUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    category: MemoryCategory
    agent_id: str = Field(default="all", min_length=2, max_length=40)


class MemoryRead(BaseModel):
    id: str
    content: str
    category: MemoryCategory
    agent_id: str
    created_at: datetime
    updated_at: datetime


ApprovalStatus = Literal["pending", "approved", "rejected"]


class ToolProposalCreate(BaseModel):
    agent_id: str = Field(min_length=2, max_length=40)
    tool_name: str = Field(min_length=2, max_length=60)
    summary: str = Field(min_length=1, max_length=240)
    details: dict = Field(default_factory=dict)


class ToolApprovalDecision(BaseModel):
    decision: Literal["approved", "rejected"]


class ToolApprovalRead(BaseModel):
    id: str
    agent_id: str
    tool_name: str
    summary: str
    details: dict
    status: ApprovalStatus
    created_at: datetime
    decided_at: datetime | None = None


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    assigned_agents: list[str] = Field(default_factory=list, max_length=9)


class ProjectAssignmentsUpdate(BaseModel):
    assigned_agents: list[str] = Field(max_length=9)


class ProjectStatusUpdate(BaseModel):
    status: Literal["active", "archived"]


class ProjectRead(BaseModel):
    id: str
    name: str
    description: str
    status: Literal["active", "archived"]
    assigned_agents: list[str]
    workspace_path: str | None = None
    created_at: str
    updated_at: str


class AgentPlanCreate(BaseModel):
    request: str = Field(min_length=1, max_length=4000)
    provider: Literal["groq", "gemini"]
    slot: int = Field(default=1, ge=1, le=4)
    model: str = Field(min_length=2, max_length=100)
    project_id: str | None = Field(default=None, min_length=1, max_length=80)


class MaximusPlanCreate(BaseModel):
    request: str = Field(min_length=1, max_length=4000)
    project_id: str | None = Field(default=None, min_length=1, max_length=80)


class AgentPlanDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    feedback: str = Field(default="", max_length=1000)


class AgentPlanStep(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    agent_id: str = Field(min_length=2, max_length=40, pattern=r"^[a-z][a-z0-9_]*$")
    objective: str = Field(min_length=1, max_length=600)


class AgentPlanRead(BaseModel):
    id: str
    request: str
    provider: Literal["groq", "gemini"]
    model: str
    project_id: str | None = None
    plan: list[AgentPlanStep]
    status: Literal["pending", "approved", "rejected"]
    created_at: datetime
    decided_at: datetime | None = None
