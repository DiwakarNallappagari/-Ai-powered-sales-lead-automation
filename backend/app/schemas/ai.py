import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.networks import AnyHttpUrl


class ResearchRequest(BaseModel):
    additional_context: str | None = Field(default=None, max_length=2000)


class ResearchSource(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    url: AnyHttpUrl
    cited_text: str | None = Field(default=None, max_length=2000)


class ResearchContent(BaseModel):
    summary: str = Field(min_length=1, max_length=4000)
    industry: str | None = Field(default=None, max_length=200)
    business_model: str | None = Field(default=None, max_length=1000)
    employee_range: str | None = Field(default=None, max_length=120)
    products_services: list[str] = Field(default_factory=list, max_length=20)
    potential_customer_fit: str = Field(default="", max_length=2000)
    confidence_score: int = Field(default=0, ge=0, le=100)
    business_needs: list[str] = Field(default_factory=list, max_length=12)
    product_opportunities: list[str] = Field(default_factory=list, max_length=12)
    evidence_notes: list[str] = Field(default_factory=list, max_length=12)
    uncertainties: list[str] = Field(default_factory=list, max_length=12)
    unknown_fields: list[str] = Field(default_factory=list, max_length=20)


class ResearchReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    lead_id: uuid.UUID | None
    provider: str
    model_name: str
    status: str
    summary: str
    business_needs: list[str]
    product_opportunities: list[str]
    evidence_notes: list[str]
    uncertainties: list[str]
    industry: str | None = None
    business_model: str | None = None
    employee_range: str | None = None
    products_services: list[str] = Field(default_factory=list)
    potential_customer_fit: str = ""
    confidence_score: int = Field(default=0, ge=0, le=100)
    sources: list[ResearchSource] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)
    created_at: datetime


class OutreachRequest(BaseModel):
    tone: str = Field(default="consultative", min_length=2, max_length=50)
    additional_context: str | None = Field(default=None, max_length=2000)


class OutreachContent(BaseModel):
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=10000)


class OutreachDraftUpdate(BaseModel):
    subject: str | None = Field(default=None, min_length=1, max_length=255)
    body: str | None = Field(default=None, min_length=1, max_length=10000)
    tone: str | None = Field(default=None, min_length=2, max_length=50)
    status: Literal["draft", "approved", "archived"] | None = None


class OutreachDraftRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lead_id: uuid.UUID
    subject: str
    body: str
    tone: str
    status: str
    model_name: str
    context_used: dict[str, object]
    approved_at: datetime | None
    created_at: datetime
