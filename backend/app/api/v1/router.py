from fastapi import APIRouter, Depends

from app.api.v1.endpoints import ai, analytics, companies, leads, scoring, webhooks, workflows
from app.core.config import Settings, get_settings

api_v1_router = APIRouter()
api_v1_router.include_router(ai.router)
api_v1_router.include_router(ai.outreach_router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(leads.router)
api_v1_router.include_router(companies.router)
api_v1_router.include_router(scoring.router)
api_v1_router.include_router(webhooks.router)
api_v1_router.include_router(workflows.router)


@api_v1_router.get("/meta", tags=["system"], summary="Safe API runtime metadata")
def api_meta(settings: Settings = Depends(get_settings)) -> dict[str, object]:
    """Expose non-sensitive configuration flags for frontend diagnostics."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "api_prefix": settings.API_V1_PREFIX,
        "ai_configured": settings.ai_configured,
        "ai_model": settings.ANTHROPIC_MODEL,
        "scheduler_enabled": settings.SCHEDULER_ENABLED,
    }
