"""Typed application settings loaded from environment variables and project .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    openrouter_fallback_models: str = "nvidia/nemotron-3.5-super-vl:free,openrouter/free"
    llm_max_tokens: int = Field(default=4096, ge=256, le=16384)
    llm_timeout: float = Field(default=120.0, gt=0, le=600)

    # Shared password for the built-in web UI and secret used to sign login cookies.
    app_access_password: str = ""
    session_secret: str = ""
    session_cookie_secure: bool = True
    session_max_age_seconds: int = Field(default=43200, ge=300, le=604800)

    # Optional shared bearer key for the OpenAI-compatible /v1 API.
    # The browser UI never receives this key.
    api_key: str = ""
    cors_origins: str = ""
    max_concurrent_runs: int = Field(default=2, ge=1, le=32)
    max_history_messages: int = Field(default=10, ge=2, le=100)
    recursion_limit: int = Field(default=25, ge=5, le=100)
    max_input_chars: int = Field(default=100_000, ge=1_000, le=1_000_000)
    log_level: str = "INFO"
    tavily_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
