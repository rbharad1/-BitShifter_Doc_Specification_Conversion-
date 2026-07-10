"""Provider-neutral model gateway contracts."""

from __future__ import annotations

from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, Field

ResponseT = TypeVar("ResponseT", bound=BaseModel)


class ModelRequest(BaseModel):
    """Structured request passed to a model provider."""

    model_config = ConfigDict(extra="forbid")

    task: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    system_prompt: str = Field(min_length=1)
    input_payload: dict[str, Any]
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_retries: int = Field(default=2, ge=0)


class ModelUsage(BaseModel):
    """Provider usage metadata when available."""

    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)


class ModelResponse(BaseModel):
    """Structured response returned by a model provider."""

    model_config = ConfigDict(extra="forbid")

    model_name: str = Field(min_length=1)
    output: dict[str, Any]
    usage: ModelUsage = Field(default_factory=ModelUsage)
    raw_response: dict[str, Any] = Field(default_factory=dict)


class ModelGateway(Protocol):
    """Protocol implemented by all model providers."""

    async def complete_json(self, request: ModelRequest) -> ModelResponse:
        """Return structured JSON output for a typed request."""
