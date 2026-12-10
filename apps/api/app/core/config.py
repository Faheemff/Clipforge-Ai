"""Typed application configuration sourced from environment variables."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration shared by the API and processing worker."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_env: str = "development"
    app_secret_key: SecretStr = SecretStr("unsafe-development-key-change-me")
    auth_cookie_name: str = "clipforge_session"
    auth_token_hours: int = Field(default=12, ge=1, le=168)
    database_url: str = "sqlite+aiosqlite:///./clipforge.db"
    redis_url: str = "redis://localhost:6379/0"
    web_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_public_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "clipforge"
    s3_access_key: SecretStr = SecretStr("clipforge")
    s3_secret_key: SecretStr = SecretStr("clipforge-local-secret")
    s3_region: str = "us-east-1"
    temp_root: str = "/tmp/clipforge"
    retention_days: int = Field(default=7, ge=1, le=365)
    worker_concurrency: int = Field(default=2, ge=1, le=16)
    render_concurrency: int = Field(default=2, ge=1, le=8)
    whisper_model: str = "base"
    whisper_device: str = "cpu"
    llm_provider: str = "none"
    llm_model: str = ""
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    ollama_base_url: str = "http://localhost:11434"
    image_provider: str = "local"
    image_api_key: SecretStr | None = None
    tts_provider: str = "local"
    tts_api_key: SecretStr | None = None

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.web_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance."""

    return Settings()
