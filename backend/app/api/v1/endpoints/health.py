from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import Engine

from app.core.config import Settings, get_settings
from app.core.database import check_database_connection, engine

router = APIRouter(tags=["health"])


def get_db_engine() -> Engine:
    """Dependency hook so tests can swap or mock the active SQLAlchemy engine."""
    return engine


@router.get("/health", summary="Service liveness and component status")
def health_check(
    settings: Settings = Depends(get_settings),
    db_engine: Engine = Depends(get_db_engine),
) -> dict[str, object]:
    db_connected, db_status = check_database_connection(db_engine)
    return {
        "status": "ok" if db_connected else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "database": {
            "connected": db_connected,
            "status": db_status,
        },
    }


@router.get("/health/ready", summary="Database readiness probe")
def readiness_check(
    response: Response,
    db_engine: Engine = Depends(get_db_engine),
) -> dict[str, object]:
    db_connected, db_status = check_database_connection(db_engine)
    if not db_connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "ready": db_connected,
        "database": db_status,
    }
