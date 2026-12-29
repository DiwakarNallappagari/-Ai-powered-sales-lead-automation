import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

METHODOLOGY_NOTE = (
    "Heuristic ICP fit score (0-100) computed from transparent configurable rules. "
    "This is NOT a scientifically validated predictive conversion probability."
)


class ScoringCriteria(BaseModel):
    ruleset_version: str = Field(default="v1.0", max_length=40)
    target_industries: list[str] = Field(
        default_factory=lambda: [
            "fintech",
            "b2b saas",
            "saas",
            "healthtech",
            "cybersecurity",
            "ai / data",
            "cloud infrastructure",
            "enterprise software",
        ]
    )
    adjacent_industries: list[str] = Field(
        default_factory=lambda: [
            "software",
            "technology",
            "e-commerce",
            "developer tools",
            "insurtech",
            "regtech",
        ]
    )
    target_countries: list[str] = Field(
        default_factory=lambda: [
            "germany",
            "united kingdom",
            "netherlands",
            "france",
            "sweden",
            "spain",
            "ireland",
            "united states",
            "canada",
            "switzerland",
        ]
    )
    target_employee_min: int = Field(default=25, ge=1)
    target_employee_max: int = Field(default=1000, ge=1)

    industry_weight: int = Field(default=25, ge=0, le=100)
    company_size_weight: int = Field(default=20, ge=0, le=100)
    seniority_authority_weight: int = Field(default=30, ge=0, le=100)
    completeness_weight: int = Field(default=15, ge=0, le=100)
    market_intent_weight: int = Field(default=10, ge=0, le=100)

    @model_validator(mode="after")
    def validate_weights_and_bounds(self) -> "ScoringCriteria":
        total_weight = (
            self.industry_weight
            + self.company_size_weight
            + self.seniority_authority_weight
            + self.completeness_weight
            + self.market_intent_weight
        )
        if total_weight != 100:
            raise ValueError(f"Scoring weights must sum to 100 (got {total_weight})")
        if self.target_employee_min > self.target_employee_max:
            raise ValueError("target_employee_min must be <= target_employee_max")
        return self


class ScoringFactor(BaseModel):
    factor: str
    points: int = Field(ge=0)
    max_points: int = Field(ge=0)
    matched_value: str | None = None
    explanation: str


class ScoreLeadRequest(BaseModel):
    criteria: ScoringCriteria | None = None
    update_status_if_new: bool = True


class BulkScoreRequest(BaseModel):
    lead_ids: list[uuid.UUID] | None = None
    criteria: ScoringCriteria | None = None
    update_status_if_new: bool = True


class LeadScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lead_id: uuid.UUID
    score: int
    category: str
    ruleset_version: str
    factor_breakdown: list[dict[str, Any]]
    missing_fields: list[str]
    recommended_action: str
    methodology_note: str = METHODOLOGY_NOTE
    is_latest: bool
    created_at: datetime


class BulkScoreResponse(BaseModel):
    workflow_execution_id: uuid.UUID
    scored_count: int
    scores: list[LeadScoreResponse]


class ScoringCriteriaResponse(BaseModel):
    criteria: ScoringCriteria
    thresholds: dict[str, str]
    methodology_note: str = METHODOLOGY_NOTE
