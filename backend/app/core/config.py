from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Environment & API ---
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    LOG_LEVEL: str = "INFO"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_AUTH_TOKEN: str = Field(
        default="dev-local-token",
        description="Bearer token for control-plane API endpoints",
    )

    # --- Databases ---
    RUNTIME_DATABASE_URL: str = (
        "postgresql+asyncpg://agent_runtime:changeme@localhost:5432/agentkernel_runtime"
    )
    DEMO_SQL_RO_URL: str = (
        "postgresql+asyncpg://agent_ro:changeme@localhost:5433/agentkernel_demo"
    )
    # Admin URL is strictly for seeding/migrations; NEVER pass to agent tools.
    DEMO_SQL_ADMIN_URL: str = (
        "postgresql+asyncpg://demo_admin:changeme@localhost:5433/agentkernel_demo"
    )

    # --- Connection Pooling (tuned for 10+ concurrent 30-step runs) ---
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT_SEC: int = 30
    DB_POOL_RECYCLE_SEC: int = 1800

    # --- LLM Provider ---
    LLM_PROVIDER: Literal["mock", "openai_compatible", "ollama"] = "mock"
    LLM_BASE_URL: str = "http://localhost:11434/v1"
    LLM_API_KEY: str = "replace-with-real-key"
    LLM_MODEL: str = "qwen2.5:7b-instruct"
    LLM_TIMEOUT_SEC: int = 60

    # --- Run Budgets & Guardrails ---
    DEFAULT_MAX_STEPS: int = 30
    DEFAULT_MAX_TOKENS: int = 64000
    DEFAULT_MAX_WALL_SECONDS: int = 180
    WEB_FETCH_TIMEOUT_SECONDS: int = 10
    WEB_FETCH_MAX_BYTES: int = 262144
    WEB_FETCH_LOCAL_TEST_ALLOWLIST: list[str] = Field(default_factory=list)

    # --- Workspace & Sandbox ---
    WORKSPACE_ROOT: Path = Path("/tmp/agentkernel_workspaces")
    SANDBOX_MODE: Literal["docker", "local"] = "docker"
    SANDBOX_ALLOW_SUBPROCESS_FALLBACK: bool = False
    SANDBOX_DOCKER_IMAGE: str = "python:3.12-slim"
    SANDBOX_TIMEOUT_SECONDS: int = 10
    SANDBOX_MEMORY_MB: int = 256

    # --- Observability ---
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://localhost:4317"
    PROMETHEUS_ENABLED: bool = True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
