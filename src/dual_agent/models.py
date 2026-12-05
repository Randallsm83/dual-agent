"""Pydantic models for configuration and run state."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AgentRole(str, Enum):
    FAST = "fast"
    DEEP = "deep"


class AgentConfig(BaseModel):
    """Configuration for a single agent backend."""

    model: str = "auto-efficient"
    skill: Optional[str] = None


class DualAgentConfig(BaseModel):
    """Top-level configuration."""

    fast: AgentConfig = Field(default_factory=lambda: AgentConfig(model="auto-efficient"))
    deep: AgentConfig = Field(
        default_factory=lambda: AgentConfig(
            model="claude-4-5-sonnet-thinking",
            skill="Randallsm83/dual-agent:deep-research",
        )
    )
    repositories: list[str] = Field(default_factory=list)
    environment_id: Optional[str] = None
    poll_interval: float = 5.0
    open_on_spawn: bool = True


class RunStatus(BaseModel):
    """Tracks state of a single agent run."""

    role: AgentRole
    run_id: str
    state: str = "QUEUED"
    title: str = ""
    session_link: Optional[str] = None
    started_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @property
    def is_terminal(self) -> bool:
        return self.state in ("SUCCEEDED", "FAILED", "CANCELLED")

    @property
    def emoji(self) -> str:
        return "⚡" if self.role == AgentRole.FAST else "🔬"

    @property
    def label(self) -> str:
        return "Fast" if self.role == AgentRole.FAST else "Deep Research"
