import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PipelineCount(BaseModel):
    status: str
    count: int


class ActivityItem(BaseModel):
    id: uuid.UUID
    action: str
    summary: str
    occurred_at: datetime


class AuditHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    entity_type: str
    entity_id: str
    changes: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None
    created_at: datetime


class AnalyticsOverview(BaseModel):
    total_leads: int
    qualified_leads: int
    hot_leads: int
    due_followups: int
    scored_leads: int
    average_score: int | None
    pipeline: list[PipelineCount]
    recent_activity: list[ActivityItem]
