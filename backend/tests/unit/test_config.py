import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_cors_origins_parsing() -> None:
    cfg = Settings(
        APP_ENV="test",
        CORS_ORIGINS="http://localhost:5173, http://127.0.0.1:5173 , ",
    )
    assert cfg.cors_origins_list == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_api_prefix_normalization() -> None:
    cfg = Settings(APP_ENV="test", API_V1_PREFIX="api/v1/")
    assert cfg.API_V1_PREFIX == "/api/v1"


def test_invalid_log_level_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(APP_ENV="test", LOG_LEVEL="VERBOSE")


def test_ai_configured_reflects_secret_presence() -> None:
    empty_cfg = Settings(APP_ENV="test", ANTHROPIC_API_KEY="")
    configured_cfg = Settings(APP_ENV="test", ANTHROPIC_API_KEY="sk-ant-test-123")
    assert empty_cfg.ai_configured is False
    assert configured_cfg.ai_configured is True
