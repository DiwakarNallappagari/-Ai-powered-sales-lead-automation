from fastapi import APIRouter

from app.schemas.scoring import ScoringCriteria, ScoringCriteriaResponse

router = APIRouter(prefix="/scoring", tags=["scoring"])


@router.get("/criteria", response_model=ScoringCriteriaResponse)
def get_default_scoring_criteria() -> ScoringCriteriaResponse:
    return ScoringCriteriaResponse(
        criteria=ScoringCriteria(),
        thresholds={
            "high_priority": "80-100",
            "qualified": "60-79",
            "nurture": "35-59",
            "low_priority": "0-34",
        },
    )
