"""Base class for typed model-backed agents."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from hardware_spec_compiler.exceptions import AgentOutputValidationError
from hardware_spec_compiler.model_gateway.base import ModelGateway, ModelRequest

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)


class TypedAgent(Generic[InputT, OutputT]):
    """Model-backed agent that validates every response against a Pydantic contract."""

    agent_name: str
    prompt_version: str
    output_model: type[OutputT]

    def __init__(
        self, gateway: ModelGateway, temperature: float = 0.0, max_retries: int = 2
    ) -> None:
        self.gateway = gateway
        self.temperature = temperature
        self.max_retries = max_retries

    async def run(self, input_model: InputT) -> OutputT:
        """Run the agent and validate its structured JSON response."""

        response = await self.gateway.complete_json(
            ModelRequest(
                task=self.agent_name,
                prompt_version=self.prompt_version,
                system_prompt=self.system_prompt(),
                input_payload=input_model.model_dump(mode="json"),
                temperature=self.temperature,
                max_retries=self.max_retries,
            )
        )
        try:
            return self.output_model.model_validate(response.output)
        except ValidationError as exc:
            raise AgentOutputValidationError(
                f"{self.agent_name} returned invalid structured output: {exc}"
            ) from exc

    def system_prompt(self) -> str:
        """Return the versioned system prompt for this agent."""

        raise NotImplementedError
