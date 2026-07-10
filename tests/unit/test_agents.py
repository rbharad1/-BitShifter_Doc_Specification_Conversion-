import pytest

from hardware_spec_compiler.agents.models import AgentInput, SectionLabel
from hardware_spec_compiler.agents.structure_agent import StructureAgent
from hardware_spec_compiler.exceptions import AgentOutputValidationError
from hardware_spec_compiler.model_gateway.base import ModelRequest
from hardware_spec_compiler.model_gateway.mock import MockModelGateway


@pytest.mark.asyncio
async def test_typed_agent_validates_mock_gateway_output() -> None:
    gateway = MockModelGateway(handlers={"structure_agent": _classification_handler})
    agent = StructureAgent(gateway)

    output = await agent.run(
        AgentInput(
            run_id="run-1",
            document_id="doc-1",
            section_id="sec-1",
            section_title="Architecture",
            section_text="The DMA architecture contains AXI interfaces.",
        )
    )

    assert output.classifications[0].section_id == "sec-1"
    assert output.classifications[0].label == SectionLabel.ARCHITECTURE


@pytest.mark.asyncio
async def test_typed_agent_rejects_invalid_gateway_output() -> None:
    gateway = MockModelGateway(handlers={"structure_agent": lambda _: {"bad": "shape"}})
    agent = StructureAgent(gateway)

    with pytest.raises(AgentOutputValidationError):
        await agent.run(AgentInput(run_id="run-1", document_id="doc-1", section_id="sec-1"))


def _classification_handler(request: ModelRequest) -> dict[str, object]:
    return {
        "classifications": [
            {
                "section_id": request.input_payload["section_id"],
                "label": "ARCHITECTURE",
                "confidence": 0.92,
                "rationale": "architecture keyword present",
            }
        ]
    }
