"""Application configuration and environment variable loading."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    inferx_base_url: str = Field(default="https://api.inferx.example/v1")
    inferx_api_key: str = Field(default="")
    inferx_model: str = Field(default="gemma-4-31b")
    aria_max_steps: PositiveInt = Field(default=20)
    aria_timeout_seconds: PositiveInt = Field(default=30)
    aria_memory_path: str = Field(default=".aria_memory")
    inferx_timeout_seconds: PositiveInt = Field(default=60)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def memory_path(self) -> Path:
        """Return fully resolved long-term memory path."""

        return Path(self.aria_memory_path).expanduser().resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get a cached settings instance."""

    return Settings()
