import re
from dataclasses import dataclass

from app.models.company import Company
from app.models.enums import LeadScoreCategory
from app.models.lead import Lead
from app.schemas.scoring import ScoringCriteria, ScoringFactor

_EXEC_KEYWORDS = (
    "ciso",
    "cto",
    "ceo",
    "coo",
    "cfo",
    "chief ",
    "founder",
    "co-founder",
    "vp ",
    "vp,",
    "vice president",
    "head of",
)
_DIRECTOR_KEYWORDS = ("director", "compliance lead", "security lead", "engineering lead", "principal")
_MANAGER_KEYWORDS = ("manager", "architect", "senior", "lead")
_DOMAIN_BONUS_KEYWORDS = ("security", "compliance", "governance", "risk", "privacy", "trust")
_HIGH_INTENT_SOURCES = {"inbound_web", "partner_referral", "webhook"}


@dataclass(frozen=True)
class ScoringResult:
    score: int
    category: LeadScoreCategory
    ruleset_version: str
    factor_breakdown: list[ScoringFactor]
    missing_fields: list[str]
    recommended_action: str


def _parse_employee_estimate(company: Company | None) -> tuple[int | None, str | None]:
    if not company:
        return None, None
    if company.employee_count is not None:
        return company.employee_count, str(company.employee_count)
    if company.employee_range:
        raw = company.employee_range.strip()
        numbers = [int(n) for n in re.findall(r"\d+", raw.replace(",", ""))]
        if len(numbers) >= 2:
            return (numbers[0] + numbers[1]) // 2, raw
        if len(numbers) == 1:
            return numbers[0], raw
    return None, None


def _score_industry(company: Company | None, criteria: ScoringCriteria) -> tuple[ScoringFactor, bool]:
    max_pts = criteria.industry_weight
    industry = company.industry.strip() if company and company.industry else None
    if not industry:
        return (
            ScoringFactor(
                factor="industry_relevance",
                points=0,
                max_points=max_pts,
                matched_value=None,
                explanation="Company industry is missing; enrich to verify ICP fit.",
            ),
            True,
        )

    lower = industry.lower()
    targets = [item.lower() for item in criteria.target_industries]
    adjacent = [item.lower() for item in criteria.adjacent_industries]

    if any(t in lower or lower in t for t in targets):
        pts = max_pts
        explanation = f"'{industry}' matches a primary target B2B segment."
    elif any(a in lower or lower in a for a in adjacent):
        pts = round(max_pts * 0.56)
        explanation = f"'{industry}' is an adjacent segment with moderate fit."
    else:
        pts = round(max_pts * 0.2)
        explanation = f"'{industry}' is outside configured primary target industries."

    return (
        ScoringFactor(
            factor="industry_relevance",
            points=pts,
            max_points=max_pts,
            matched_value=industry,
            explanation=explanation,
        ),
        False,
    )


def _score_company_size(
    company: Company | None, criteria: ScoringCriteria
) -> tuple[ScoringFactor, bool]:
    max_pts = criteria.company_size_weight
    estimate, display = _parse_employee_estimate(company)
    if estimate is None:
        return (
            ScoringFactor(
                factor="company_size",
                points=0,
                max_points=max_pts,
                matched_value=None,
                explanation="Company headcount/range is missing.",
            ),
            True,
        )

    low, high = criteria.target_employee_min, criteria.target_employee_max
    if low <= estimate <= high:
        pts = max_pts
        explanation = f"Estimated size ({display}) is within target band ({low}-{high})."
    elif (low * 0.5) <= estimate < low or high < estimate <= (high * 2.5):
        pts = round(max_pts * 0.55)
        explanation = f"Estimated size ({display}) is near the target band ({low}-{high})."
    else:
        pts = round(max_pts * 0.2)
        explanation = f"Estimated size ({display}) falls outside the target band ({low}-{high})."

    return (
        ScoringFactor(
            factor="company_size",
            points=pts,
            max_points=max_pts,
            matched_value=display,
            explanation=explanation,
        ),
        False,
    )


def _score_authority(lead: Lead, criteria: ScoringCriteria) -> tuple[ScoringFactor, bool]:
    max_pts = criteria.seniority_authority_weight
    title = lead.job_title.strip() if lead.job_title else None
    if not title:
        return (
            ScoringFactor(
                factor="decision_making_authority",
                points=0,
                max_points=max_pts,
                matched_value=None,
                explanation="Job title is missing; unable to assess buying authority.",
            ),
            True,
        )

    lower = title.lower()
    domain_bonus = any(kw in lower for kw in _DOMAIN_BONUS_KEYWORDS)

    if any(kw in lower for kw in _EXEC_KEYWORDS):
        ratio = 1.0
        explanation = f"'{title}' indicates executive or budget-holding authority."
    elif any(kw in lower for kw in _DIRECTOR_KEYWORDS):
        ratio = 0.8 if domain_bonus else 0.72
        explanation = f"'{title}' indicates director/lead-level influence."
    elif any(kw in lower for kw in _MANAGER_KEYWORDS):
        ratio = 0.55 if domain_bonus else 0.45
        explanation = f"'{title}' indicates manager/practitioner-level influence."
    else:
        ratio = 0.3 if domain_bonus else 0.2
        explanation = f"'{title}' appears to be an individual contributor or non-buyer role."

    if domain_bonus and ratio < 1.0:
        explanation += " Bonus applied for security/compliance/governance relevance."

    pts = min(max_pts, round(max_pts * ratio))
    return (
        ScoringFactor(
            factor="decision_making_authority",
            points=pts,
            max_points=max_pts,
            matched_value=title,
            explanation=explanation,
        ),
        False,
    )


def _score_completeness(
    lead: Lead, company: Company | None, criteria: ScoringCriteria
) -> tuple[ScoringFactor, list[str]]:
    max_pts = criteria.completeness_weight
    checks = [
        ("lead.job_title", bool(lead.job_title)),
        ("lead.phone", bool(lead.phone)),
        ("company.name", bool(company and company.name)),
        ("company.normalized_domain", bool(company and company.normalized_domain)),
        ("company.industry", bool(company and company.industry)),
        ("company.description", bool(company and company.description)),
    ]
    missing = [name for name, present in checks if not present]
    present_count = len(checks) - len(missing)
    pts = round(max_pts * (present_count / len(checks)))
    explanation = f"{present_count}/{len(checks)} key profile fields are populated."
    return (
        ScoringFactor(
            factor="information_completeness",
            points=pts,
            max_points=max_pts,
            matched_value=f"{present_count}/{len(checks)}",
            explanation=explanation,
        ),
        missing,
    )


def _score_market_and_intent(
    lead: Lead, company: Company | None, criteria: ScoringCriteria
) -> tuple[ScoringFactor, bool]:
    max_pts = criteria.market_intent_weight
    country = company.country.strip() if company and company.country else None
    country_missing = country is None
    country_score = 0.0

    if country:
        target_countries = {c.lower() for c in criteria.target_countries}
        country_score = 0.6 if country.lower() in target_countries else 0.2

    source = (lead.source or "").strip().lower()
    intent_score = 0.4 if source in _HIGH_INTENT_SOURCES else 0.15

    pts = min(max_pts, round(max_pts * (country_score + intent_score)))
    parts = []
    if country:
        parts.append(f"country='{country}'")
    else:
        parts.append("country missing")
    parts.append(f"source='{source or 'unknown'}'")

    return (
        ScoringFactor(
            factor="market_and_intent",
            points=pts,
            max_points=max_pts,
            matched_value=", ".join(parts),
            explanation=(
                f"Region and acquisition intent evaluated from {', '.join(parts)}."
            ),
        ),
        country_missing,
    )


def _classify_score(score: int) -> LeadScoreCategory:
    if score >= 80:
        return LeadScoreCategory.HIGH_PRIORITY
    if score >= 60:
        return LeadScoreCategory.QUALIFIED
    if score >= 35:
        return LeadScoreCategory.NURTURE
    return LeadScoreCategory.LOW_PRIORITY


def _recommend_action(category: LeadScoreCategory, missing_fields: list[str]) -> str:
    enrich_hint = ""
    core_missing = [f for f in missing_fields if f != "lead.phone"]
    if core_missing:
        enrich_hint = f" Enrich missing fields first: {', '.join(core_missing[:3])}."

    if category == LeadScoreCategory.HIGH_PRIORITY:
        return (
            "Run AI company research and draft personalized outreach for human review "
            "immediately." + enrich_hint
        )
    if category == LeadScoreCategory.QUALIFIED:
        return (
            "Run AI company research to verify fit and queue for consultative outreach."
            + enrich_hint
        )
    if category == LeadScoreCategory.NURTURE:
        return (
            "Add to light-touch nurture sequence or identify a more senior stakeholder."
            + enrich_hint
        )
    return (
        "Deprioritize active outbound; revisit only if target ICP criteria change." + enrich_hint
    )


def evaluate_lead(
    lead: Lead,
    company: Company | None,
    criteria: ScoringCriteria | None = None,
) -> ScoringResult:
    """Compute a transparent, deterministic heuristic lead score (0-100)."""
    cfg = criteria or ScoringCriteria()
    missing_fields: list[str] = []

    industry_factor, industry_missing = _score_industry(company, cfg)
    size_factor, size_missing = _score_company_size(company, cfg)
    auth_factor, auth_missing = _score_authority(lead, cfg)
    completeness_factor, completeness_missing = _score_completeness(lead, company, cfg)
    intent_factor, country_missing = _score_market_and_intent(lead, company, cfg)

    if industry_missing:
        missing_fields.append("company.industry")
    if size_missing:
        missing_fields.append("company.employee_count")
    if auth_missing:
        missing_fields.append("lead.job_title")
    if country_missing:
        missing_fields.append("company.country")
    for field in completeness_missing:
        if field not in missing_fields:
            missing_fields.append(field)

    factors = [
        industry_factor,
        size_factor,
        auth_factor,
        completeness_factor,
        intent_factor,
    ]
    total_score = max(0, min(100, sum(f.points for f in factors)))
    category = _classify_score(total_score)
    recommended_action = _recommend_action(category, missing_fields)

    return ScoringResult(
        score=total_score,
        category=category,
        ruleset_version=cfg.ruleset_version,
        factor_breakdown=factors,
        missing_fields=missing_fields,
        recommended_action=recommended_action,
    )
