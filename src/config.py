"""All settings in one place, read from environment variables or .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    # tried in order when the main model is down or rate limited (comma separated)
    openrouter_fallback_models: str = "nvidia/nemotron-3.5-super-vl:free,openrouter/free"
    llm_max_tokens: int = 4096
    llm_timeout: float = 120.0

    api_key: str = ""  # empty = no auth (local development only)
    cors_origins: str = ""  # comma separated; empty = no browser cross-origin access
    max_concurrent_runs: int = 2
    max_history_messages: int = 10
    recursion_limit: int = 25
    log_level: str = "INFO"

    tavily_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
