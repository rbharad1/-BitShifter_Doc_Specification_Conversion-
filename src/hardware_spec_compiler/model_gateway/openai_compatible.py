"""OpenAI-compatible model gateway placeholder with explicit dependency boundary."""

from hardware_spec_compiler.model_gateway.base import ModelRequest, ModelResponse


class OpenAICompatibleModelGateway:
    """Provider-neutral shell for future OpenAI-compatible JSON calls."""

    def __init__(self, base_url: str, api_key: str, model_name: str) -> None:
        self.base_url = base_url
        self.api_key = api_key
        self.model_name = model_name

    async def complete_json(self, request: ModelRequest) -> ModelResponse:
        """OpenAI-compatible transport is implemented in the agentic extraction phase."""

        raise NotImplementedError(
            "OpenAI-compatible transport is intentionally deferred until agentic extraction. "
            "Use MockModelGateway for local tests."
        )
