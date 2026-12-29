import pytest
from pydantic import ValidationError

from app.models.company import Company
from app.models.enums import LeadScoreCategory
from app.models.lead import Lead
from app.schemas.scoring import ScoringCriteria
from app.services.scoring_engine import evaluate_lead


def test_high_priority_icp_lead_scores_high() -> None:
    company = Company(
        name="NordVault Financial",
        normalized_domain="nordvault.example",
        industry="FinTech",
        employee_count=140,
        country="Germany",
        description="B2B treasury automation platform serving mid-market CFO teams.",
    )
    lead = Lead(
        email="hanna@nordvault.example",
        normalized_email="hanna@nordvault.example",
        first_name="Hanna",
        last_name="Weber",
        job_title="VP of Security & Compliance",
        phone="+49 30 5550101",
        source="inbound_web",
    )

    result = evaluate_lead(lead, company)
    assert result.score >= 90
    assert result.category == LeadScoreCategory.HIGH_PRIORITY
    assert result.missing_fields == []
    assert sum(f.points for f in result.factor_breakdown) == result.score
    assert "research" in result.recommended_action.lower()


def test_sparse_low_fit_lead_scores_low_and_lists_missing_fields() -> None:
    company = Company(
        name="Local Print Shop",
        normalized_domain="localprint.example",
        industry="Print Services",
        employee_range="1-10",
    )
    lead = Lead(
        email="ops@localprint.example",
        normalized_email="ops@localprint.example",
        first_name="Owen",
        last_name="Murphy",
        job_title=None,
        source="manual",
    )

    result = evaluate_lead(lead, company)
    assert result.score < 35
    assert result.category == LeadScoreCategory.LOW_PRIORITY
    assert "lead.job_title" in result.missing_fields
    assert "company.country" in result.missing_fields
    assert "company.description" in result.missing_fields


def test_employee_range_midpoint_parsing() -> None:
    company = Company(
        name="MidRange SaaS",
        normalized_domain="midrange.example",
        industry="B2B SaaS",
        employee_range="51-200",
        country="Netherlands",
    )
    lead = Lead(
        email="cto@midrange.example",
        normalized_email="cto@midrange.example",
        first_name="Sophie",
        last_name="Clarke",
        job_title="CTO",
        source="webhook",
    )

    result = evaluate_lead(lead, company)
    size_factor = next(f for f in result.factor_breakdown if f.factor == "company_size")
    assert size_factor.points == size_factor.max_points
    assert size_factor.matched_value == "51-200"


def test_custom_scoring_criteria_and_invalid_weights() -> None:
    with pytest.raises(ValidationError):
        ScoringCriteria(
            industry_weight=40,
            company_size_weight=40,
            seniority_authority_weight=30,
            completeness_weight=10,
            market_intent_weight=10,
        )

    custom = ScoringCriteria(
        ruleset_version="v2-fintech-only",
        target_industries=["print services"],
        target_employee_min=1,
        target_employee_max=20,
        industry_weight=50,
        company_size_weight=20,
        seniority_authority_weight=10,
        completeness_weight=10,
        market_intent_weight=10,
    )
    company = Company(name="Small Print", industry="Print Services", employee_count=8)
    lead = Lead(email="owner@print.example", normalized_email="owner@print.example", first_name="A")
    res = evaluate_lead(lead, company, custom)
    assert res.ruleset_version == "v2-fintech-only"
    assert res.score >= 70
