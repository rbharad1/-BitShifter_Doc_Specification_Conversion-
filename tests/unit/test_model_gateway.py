import pytest

from hardware_spec_compiler.model_gateway.base import ModelRequest
from hardware_spec_compiler.model_gateway.mock import MockModelGateway


@pytest.mark.asyncio
async def test_mock_gateway_returns_registered_handler_output() -> None:
    gateway = MockModelGateway(
        handlers={"classify": lambda request: {"task": request.task, "labels": ["ARCHITECTURE"]}}
    )
    response = await gateway.complete_json(
        ModelRequest(
            task="classify",
            prompt_version="v1",
            system_prompt="Return JSON.",
            input_payload={"section": "Architecture"},
        )
    )

    assert response.model_name == "mock-deterministic"
    assert response.output == {"task": "classify", "labels": ["ARCHITECTURE"]}
