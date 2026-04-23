from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DevLoginResponse(BaseModel):
    access_token: str
    user: dict


class ProjectRead(BaseModel):
    id: str
    name: str
    description: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class AutopilotStatusRead(BaseModel):
    tavily_configured: bool
    deepseek_configured: bool
    xhs_mcp_base_url_configured: bool
    xhs_mcp_reachable: bool | None
    xhs_mcp_login: bool | None
    xhs_username: str | None
    publishers: list[dict] = Field(default_factory=list)


class ScheduleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    topic: str = Field(min_length=1, max_length=500)
    enabled: bool = True
    interval_hours: int = Field(default=24, ge=1, le=168)
    min_quality_score: int = Field(default=70, ge=50, le=100)
    approval_mode: str = Field(default="auto")
    publisher_strategy: str = Field(default="auto")
    use_ai: bool = True


class ScheduleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    topic: str | None = Field(default=None, min_length=1, max_length=500)
    enabled: bool | None = None
    interval_hours: int | None = Field(default=None, ge=1, le=168)
    min_quality_score: int | None = Field(default=None, ge=50, le=100)
    approval_mode: str | None = None
    publisher_strategy: str | None = None
    use_ai: bool | None = None


class ScheduleRead(BaseModel):
    id: str
    project_id: str
    name: str
    topic: str
    enabled: bool
    interval_hours: int
    min_quality_score: int
    approval_mode: str
    publisher_strategy: str
    use_ai: bool
    last_status: str
    last_error: str | None
    next_run_at: datetime | None
    last_run_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SessionStateLogRead(BaseModel):
    state: str
    at: datetime
    detail: dict | None = None


class SessionRead(BaseModel):
    id: str
    project_id: str
    schedule_id: str | None
    topic: str
    state: str
    trigger_mode: str
    potential_score: int | None
    quality_score: int | None
    summary: str | None
    error: str | None
    quality: dict | None = None
    package: dict | None = None
    publish: dict | None = None
    state_history: list[SessionStateLogRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PerceptionSnapshotRead(BaseModel):
    id: str
    project_id: str
    kind: str
    query_text: str | None
    source: str
    status: str
    input_json: dict | None
    output_json: dict | None
    error: str | None
    created_at: datetime
    updated_at: datetime


class PerceptionRunRequest(BaseModel):
    keyword: str | None = None
    limit: int = Field(default=10, ge=1, le=50)
    use_ai: bool = True


class TopicRecordRead(BaseModel):
    id: str
    project_id: str
    topic_text: str
    usage_count: int
    avg_performance_score: int
    best_format: str | None
    should_avoid_until: datetime | None
    related_patterns: list[str] = Field(default_factory=list)
    updated_at: datetime


class PatternRead(BaseModel):
    id: str
    project_id: str
    name: str
    pattern_type: str
    avg_performance_score: int
    usage_count: int
    success_count: int
    status: str
    confidence: str
    updated_at: datetime
