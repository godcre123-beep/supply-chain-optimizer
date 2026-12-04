"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings with safe deterministic fallback when no LLM key is set."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: Literal["auto", "mock", "openai", "gemini"] = "auto"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    google_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    budget_limit_inr: float = 500000.0
    hitl_threshold_inr: float = 100000.0
    target_cover_days: int = 15

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    def resolve_llm_mode(self) -> Literal["openai", "gemini", "mock"]:
        """Resolve effective execution mode based on config and available API keys."""
        provider = (self.llm_provider or "auto").lower().strip()
        has_openai = bool(self.openai_api_key and self.openai_api_key.strip())
        has_gemini = bool(self.google_api_key and self.google_api_key.strip())

        if provider == "mock":
            return "mock"
        if provider == "openai":
            return "openai" if has_openai else "mock"
        if provider == "gemini":
            return "gemini" if has_gemini else "mock"

        # auto mode
        if has_gemini:
            return "gemini"
        if has_openai:
            return "openai"
        return "mock"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
