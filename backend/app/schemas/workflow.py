import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, computed_field


class WorkflowExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_name: str
    trigger_type: str
    status: str
    attempt_count: int
    max_attempts: int
    error_message: str | None
    payload_summary: dict[str, Any]
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    @computed_field
    @property
    def duration_ms(self) -> int | None:
        if self.started_at is None:
            return None
        finished_at = self.finished_at or datetime.now(self.started_at.tzinfo)
        return max(0, int((finished_at - self.started_at).total_seconds() * 1000))
