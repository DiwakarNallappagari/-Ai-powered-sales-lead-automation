import logging
from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, MetaData, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Consistent constraint naming simplifies Alembic migrations across PostgreSQL.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def build_engine(
    database_url: str,
    *,
    pool_size: int = 5,
    max_overflow: int = 5,
    connect_timeout_seconds: int = 5,
    echo: bool = False,
) -> Engine:
    """Create a configured SQLAlchemy engine for PostgreSQL (or SQLite in unit tests)."""
    kwargs: dict[str, Any] = {
        "echo": echo,
        "pool_pre_ping": True,
        "future": True,
    }

    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = pool_size
        kwargs["max_overflow"] = max_overflow
        kwargs["connect_args"] = {"connect_timeout": connect_timeout_seconds}

    return create_engine(database_url, **kwargs)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a sessionmaker bound to the provided engine."""
    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


def init_db_state(settings: Settings | None = None) -> tuple[Engine, sessionmaker[Session]]:
    """Build default engine and session factory from application settings."""
    cfg = settings or get_settings()
    db_engine = build_engine(
        cfg.DATABASE_URL,
        pool_size=cfg.DB_POOL_SIZE,
        max_overflow=cfg.DB_MAX_OVERFLOW,
        connect_timeout_seconds=cfg.DB_CONNECT_TIMEOUT_SECONDS,
        echo=False,
    )
    return db_engine, create_session_factory(db_engine)


engine, SessionLocal = init_db_state()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional DB session."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection(db_engine: Engine | None = None) -> tuple[bool, str]:
    """Run a lightweight connectivity check without exposing credentials."""
    target_engine = db_engine or engine
    try:
        with target_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "ok"
    except SQLAlchemyError as exc:
        logger.warning(
            "Database connectivity check failed",
            extra={"error_type": type(exc).__name__},
        )
        return False, "unavailable"
    except Exception as exc:  # pragma: no cover - defensive guard
        logger.warning(
            "Unexpected error during database connectivity check",
            extra={"error_type": type(exc).__name__},
        )
        return False, "unavailable"
