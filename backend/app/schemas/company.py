import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.normalization import clean_optional_text


class CompanyBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    employee_range: str | None = Field(default=None, max_length=50)
    employee_count: int | None = Field(default=None, ge=1, le=10_000_000)
    country: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Company name must not be blank")
        return cleaned

    @field_validator("industry", "employee_range", "country", "website", "description")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class CompanyCreate(CompanyBase):
    domain: str | None = Field(default=None, max_length=255)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    employee_range: str | None = Field(default=None, max_length=50)
    employee_count: int | None = Field(default=None, ge=1, le=10_000_000)
    country: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=4000)
    metadata_json: dict[str, Any] | None = None


class CompanySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    normalized_domain: str | None
    industry: str | None
    employee_range: str | None
    employee_count: int | None
    country: str | None
    website: str | None


class CompanyRead(CompanySummary):
    description: str | None
    metadata_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime
