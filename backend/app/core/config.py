from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_async_database_url(url: str) -> str:
    """Convert Render/Heroku postgres:// or postgresql:// URLs to asyncpg format."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+asyncpg://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://") and not cleaned.startswith("postgresql+"):
        return "postgresql+asyncpg://" + cleaned[len("postgresql://"):]
    return cleaned


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Core
    APP_NAME: str = "Krikbuzz Live API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    # Database (async SQLAlchemy URL)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/krikbuzz"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: str) -> str:
        return normalize_async_database_url(str(value)) if value else value

    # Auth / JWT
    JWT_SECRET: str = "dev-only-insecure-secret-change-in-production-krikbuzz-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CHANNEL_PREFIX: str = "krikbuzz:match:"

    # AI (Google Gemini)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GEMINI_TIMEOUT_SECONDS: float = 8.0
    GEMINI_MAX_RETRIES: int = 2

    # CORS / URLs
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    EXTRA_CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000"

    # Simulator
    SIMULATOR_ENABLED: bool = True
    SIMULATOR_INTERVAL_SECONDS: float = 3.0
    DEMO_MATCH_ID: str = "demo"
    SIMULATOR_LOCK_TTL_SECONDS: int = 15

    # Chat rate limit
    CHAT_RATE_LIMIT_MAX_MESSAGES: int = 5
    CHAT_RATE_LIMIT_WINDOW_SECONDS: int = 10

    @property
    def cors_origins(self) -> List[str]:
        origins = [self.FRONTEND_URL.strip()]
        if self.EXTRA_CORS_ORIGINS:
            origins.extend(
                o.strip() for o in self.EXTRA_CORS_ORIGINS.split(",") if o.strip()
            )
        # Preserve order while deduplicating
        seen = set()
        result = []
        for origin in origins:
            if origin and origin not in seen:
                seen.add(origin)
                result.append(origin)
        return result

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def has_gemini(self) -> bool:
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
