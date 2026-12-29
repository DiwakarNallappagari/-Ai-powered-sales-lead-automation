from unittest.mock import MagicMock

from fastapi import APIRouter
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError

from app.api.v1.endpoints.health import get_db_engine
from app.core.config import Settings
from app.core.database import check_database_connection
from app.main import create_app


def test_health_endpoint_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == {"connected": True, "status": "ok"}
    assert "X-Request-ID" in response.headers


def test_readiness_endpoint_ok(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"ready": True, "database": "ok"}


def test_readiness_returns_503_when_db_unavailable(test_settings: Settings) -> None:
    broken_engine = MagicMock(spec=Engine)
    broken_engine.connect.side_effect = OperationalError(
        "SELECT 1", {}, Exception("password=supersecret")
    )

    app = create_app(test_settings)
    app.dependency_overrides[get_db_engine] = lambda: broken_engine

    with TestClient(app) as tc:
        health_res = tc.get("/health")
        ready_res = tc.get("/health/ready")

    assert health_res.status_code == 200
    assert health_res.json()["status"] == "degraded"
    assert health_res.json()["database"] == {"connected": False, "status": "unavailable"}

    assert ready_res.status_code == 503
    assert ready_res.json() == {"ready": False, "database": "unavailable"}
    assert "supersecret" not in ready_res.text


def test_check_database_connection_masks_error_details() -> None:
    broken_engine = MagicMock(spec=Engine)
    broken_engine.connect.side_effect = OperationalError(
        "SELECT 1", {}, Exception("connection failed with secret-pw")
    )
    ok, status_label = check_database_connection(broken_engine)
    assert ok is False
    assert status_label == "unavailable"


def test_api_meta_exposes_no_secrets(client: TestClient) -> None:
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["api_prefix"] == "/api/v1"
    assert body["ai_configured"] is False
    assert "ANTHROPIC_API_KEY" not in body
    assert "SECRET_KEY" not in body
    assert "WEBHOOK_SECRET" not in body


def test_request_id_propagated_and_cors_enabled(client: TestClient) -> None:
    response = client.get(
        "/api/v1/meta",
        headers={
            "X-Request-ID": "custom-trace-id",
            "Origin": "http://localhost:5173",
        },
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "custom-trace-id"
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_error_envelopes_for_404_and_500(test_settings: Settings, sqlite_engine: Engine) -> None:
    app = create_app(test_settings)
    app.dependency_overrides[get_db_engine] = lambda: sqlite_engine

    boom_router = APIRouter()

    @boom_router.get("/boom")
    def trigger_boom() -> None:
        raise RuntimeError("sensitive internal detail")

    app.include_router(boom_router)

    with TestClient(app, raise_server_exceptions=False) as tc:
        not_found = tc.get("/does-not-exist")
        server_error = tc.get("/boom")

    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "http_404"
    assert "request_id" in not_found.json()["error"]

    assert server_error.status_code == 500
    assert server_error.json()["error"]["code"] == "internal_server_error"
    assert "sensitive internal detail" not in server_error.text
