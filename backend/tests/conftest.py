from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 - ensure all ORM tables are registered
from app.api.v1.endpoints.health import get_db_engine
from app.core.config import Settings
from app.core.database import Base, get_db
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        DEBUG=False,
        LOG_LEVEL="WARNING",
        DATABASE_URL="sqlite:///:memory:",
        CORS_ORIGINS="http://localhost:5173,https://example.com",
        ANTHROPIC_API_KEY="",
        SCHEDULER_ENABLED=False,
    )


@pytest.fixture
def sqlite_engine() -> Generator[Engine, None, None]:
    from sqlalchemy import create_engine

    db_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(db_engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _connection_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=db_engine)
    try:
        yield db_engine
    finally:
        Base.metadata.drop_all(bind=db_engine)
        db_engine.dispose()


@pytest.fixture
def db_session(sqlite_engine: Engine) -> Generator[Session, None, None]:
    testing_session_local = sessionmaker(
        bind=sqlite_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(test_settings: Settings, sqlite_engine: Engine) -> Generator[TestClient, None, None]:
    testing_session_local = sessionmaker(
        bind=sqlite_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    def _override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app = create_app(test_settings)
    app.dependency_overrides[get_db_engine] = lambda: sqlite_engine
    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
