import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import LeadStatus
from app.schemas.company import CompanySummary
from app.utils.normalization import clean_optional_text, is_valid_email


class LeadScoreSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    score: int
    category: str
    ruleset_version: str
    recommended_action: str
    created_at: datetime


class LeadScoreRead(LeadScoreSummary):
    factor_breakdown: list[dict[str, Any]]
    missing_fields: list[str]
    is_latest: bool


class LeadCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    first_name: str = Field(min_length=1, max_length=120)
    last_name: str = Field(default="", max_length=120)
    job_title: str | None = Field(default=None, max_length=180)
    phone: str | None = Field(default=None, max_length=50)
    source: str = Field(default="manual", max_length=80)
    status: LeadStatus = LeadStatus.NEW
    next_followup_at: datetime | None = None

    # Optional direct link or inline company creation/matching
    company_id: uuid.UUID | None = None
    company_name: str | None = Field(default=None, max_length=200)
    company_domain: str | None = Field(default=None, max_length=255)
    company_industry: str | None = Field(default=None, max_length=120)
    company_employee_range: str | None = Field(default=None, max_length=50)
    company_employee_count: int | None = Field(default=None, ge=1, le=10_000_000)
    company_country: str | None = Field(default=None, max_length=100)
    company_website: str | None = Field(default=None, max_length=500)
    company_description: str | None = Field(default=None, max_length=4000)

    @field_validator("email")
    @classmethod
    def validate_email_value(cls, value: str) -> str:
        trimmed = value.strip()
        if not is_valid_email(trimmed):
            raise ValueError("Invalid email address format")
        return trimmed

    @field_validator("first_name")
    @classmethod
    def clean_first_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("first_name must not be blank")
        return cleaned

    @field_validator("last_name")
    @classmethod
    def clean_last_name(cls, value: str) -> str:
        return " ".join(value.strip().split())

    @field_validator(
        "job_title",
        "phone",
        "company_name",
        "company_domain",
        "company_industry",
        "company_employee_range",
        "company_country",
        "company_website",
        "company_description",
    )
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class LeadUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=5, max_length=255)
    first_name: str | None = Field(default=None, min_length=1, max_length=120)
    last_name: str | None = Field(default=None, max_length=120)
    job_title: str | None = Field(default=None, max_length=180)
    phone: str | None = Field(default=None, max_length=50)
    source: str | None = Field(default=None, max_length=80)
    status: LeadStatus | None = None
    company_id: uuid.UUID | None = None
    last_contacted_at: datetime | None = None
    next_followup_at: datetime | None = None

    @field_validator("email")
    @classmethod
    def validate_email_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not is_valid_email(trimmed):
            raise ValueError("Invalid email address format")
        return trimmed

    @field_validator("first_name")
    @classmethod
    def clean_first_name_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("first_name must not be blank")
        return cleaned

    @field_validator("last_name", "job_title", "phone", "source")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID | None
    email: str
    normalized_email: str
    first_name: str
    last_name: str
    job_title: str | None
    phone: str | None
    source: str
    status: str
    is_archived: bool
    last_contacted_at: datetime | None
    next_followup_at: datetime | None
    created_at: datetime
    updated_at: datetime
    company: CompanySummary | None = None
    latest_score: LeadScoreSummary | None = None


class LeadDetail(LeadRead):
    latest_score_detail: LeadScoreRead | None = None
    research_count: int = 0
    outreach_count: int = 0
