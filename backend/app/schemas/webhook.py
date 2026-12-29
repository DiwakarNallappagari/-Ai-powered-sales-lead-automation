import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.lead import LeadCreate


class LeadCreatedWebhook(BaseModel):
    event_id: str = Field(min_length=1, max_length=160)
    event_type: Literal["lead.created"]
    source: str = Field(default="external", min_length=1, max_length=100)
    data: LeadCreate


class WebhookResult(BaseModel):
    event_id: str
    status: str
    duplicate: bool
    lead_id: uuid.UUID | None = None
