from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.analytics import AnalyticsOverview, AuditHistoryItem
from app.schemas.common import PaginatedResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
def get_analytics_overview(db: Session = Depends(get_db)) -> AnalyticsOverview:
    return AnalyticsService(db).get_overview()


@router.get("/activity", response_model=PaginatedResponse[AuditHistoryItem])
def get_activity_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    action: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditHistoryItem]:
    return AnalyticsService(db).get_activity_history(
        page=page,
        page_size=page_size,
        action=action,
    )
