"""Typed environment configuration."""

from pathlib import Path
from typing import Literal

from pydantic import Field, NonNegativeInt, PositiveInt, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class CompilerConfig(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    output_dir: Path = Path("./output")
    max_upload_size_mb: PositiveInt = 100

    llm_provider: Literal["mock", "openai_compatible", "local"] = "mock"
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "mock-deterministic"
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    llm_max_retries: NonNegativeInt = 2

    ocr_enabled: bool = False
    ocr_engine: str = "tesseract"

    mermaid_render_enabled: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("output_dir", mode="before")
    @classmethod
    def expand_output_dir(cls, value: str | Path) -> Path:
        """Expand user home markers without requiring the path to exist."""

        return Path(value).expanduser()
