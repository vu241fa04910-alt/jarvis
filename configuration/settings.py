from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Centralized application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    APP_NAME: str = "AegisFlow AI Agent"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # Security & Auth
    SECRET_KEY: str = "CHANGE_ME_DEV_ONLY_REPLACE_WITH_32_CHAR_RANDOM_SECRET"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120

    # Database (PostgreSQL)
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_automation_agent"
    )
    DATABASE_SYNC_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/ai_automation_agent"
    )

    # LLM Provider (Phase 2+)
    LLM_PROVIDER: str = "none"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""

    # n8n Automation Engine (Phase 3+)
    N8N_BASE_URL: str = "http://localhost:5678"
    N8N_API_KEY: str = ""
    N8N_WEBHOOK_SECRET: str = ""

    # Google OAuth (Phase 4+)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = (
        "http://localhost:8000/api/v1/integrations/google/callback"
    )

    # Web Research (Phase 4+)
    TAVILY_API_KEY: str = ""

    # File Storage
    UPLOAD_DIR: Path = BASE_DIR / "storage" / "uploads"
    MAX_UPLOAD_SIZE_MB: int = 25

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(v).strip() for v in value if str(v).strip()]
        return ["http://localhost:5173"]

    @property
    def is_secret_key_default(self) -> bool:
        return self.SECRET_KEY.startswith("CHANGE_ME") or len(self.SECRET_KEY) < 32

    @property
    def llm_configured(self) -> bool:
        return self.LLM_PROVIDER.lower() != "none" and bool(self.LLM_API_KEY.strip())

    @property
    def n8n_configured(self) -> bool:
        return bool(self.N8N_API_KEY.strip())

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID.strip() and self.GOOGLE_CLIENT_SECRET.strip())

    @property
    def tavily_configured(self) -> bool:
        return bool(self.TAVILY_API_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
