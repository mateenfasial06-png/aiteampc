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
