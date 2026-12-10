"""Typed contracts for growth agent requests and reviewable outputs."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

AgentType = Literal[
    "strategist",
    "planner",
    "script",
    "video",
    "seo",
    "analytics",
    "repurposing",
]


class AgentRunRequest(BaseModel):
    input: dict[str, object] = Field(default_factory=dict)


class AgentChatRequest(BaseModel):
    agent_type: AgentType
    message: Annotated[str, Field(min_length=1, max_length=8000)]


class ChannelProfileRequest(BaseModel):
    niche: Annotated[str, Field(max_length=300)] = ""
    goals: dict[str, object] = Field(default_factory=dict)
    stats: dict[str, object] = Field(default_factory=dict)
    brand_kit: dict[str, object] = Field(default_factory=dict)


class ChannelProfileResponse(ChannelProfileRequest):
    updated_at: datetime | None = None


class AgentStepResponse(BaseModel):
    id: str
    order_index: int
    tool_name: str
    input_json: dict[str, object]
    output_json: dict[str, object]
    created_at: datetime


class AgentRunResponse(BaseModel):
    id: str
    agent_type: AgentType
    input_json: dict[str, object]
    result_json: dict[str, object]
    status: str
    error_summary: str | None
    started_at: datetime
    finished_at: datetime | None
    steps: list[AgentStepResponse] = Field(default_factory=list)


class AnalyticsImportResponse(BaseModel):
    id: str
    filename: str
    row_count: int
    imported_at: datetime


class AgentInfo(BaseModel):
    id: AgentType
    name: str
    description: str
    supports_chat: bool = True


class TodayPlanResponse(BaseModel):
    date: date
    suggestions: list[dict[str, object]]
    run_id: str | None
