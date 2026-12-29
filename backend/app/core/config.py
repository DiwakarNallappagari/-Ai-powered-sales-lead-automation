from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables and optional .env files."""

    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "AI-Powered Sales Lead Automation System"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database (PostgreSQL primary target)
    DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/sales_lead_automation"
    )
    TEST_DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/sales_lead_automation_test"
    )
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 5
    DB_CONNECT_TIMEOUT_SECONDS: int = 5

    # Security & Webhooks
    SECRET_KEY: SecretStr = SecretStr("dev-only-change-me-in-production")
    WEBHOOK_SECRET: SecretStr = SecretStr("dev-only-webhook-secret-change-me")
    RATE_LIMIT_PER_MINUTE: int = 60

    # Anthropic Claude API (Stage 6)
    ANTHROPIC_API_KEY: SecretStr = SecretStr("")
    ANTHROPIC_MODEL: str = "claude-sonnet-4-20250514"
    ANTHROPIC_TIMEOUT_SECONDS: int = 30
    ANTHROPIC_MAX_RETRIES: int = 2
    AUTO_ENRICH_ON_IMPORT: bool = False
    AUTO_ENRICH_MAX_COMPANIES_PER_IMPORT: int = 5

    # Scheduler (Stage 7)
    SCHEDULER_ENABLED: bool = False
    FOLLOWUP_CHECK_INTERVAL_MINUTES: int = 60
    LEAD_PROCESSING_INTERVAL_MINUTES: int = 5

    @field_validator("LOG_LEVEL")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.strip().upper()
        if upper not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(allowed)}")
        return upper

    @field_validator("API_V1_PREFIX")
    @classmethod
    def normalize_api_prefix(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        return cleaned

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def ai_configured(self) -> bool:
        return bool(self.ANTHROPIC_API_KEY.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
