import pytest

from hardware_spec_compiler.ast.builder import DocumentASTBuilder
from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter
from hardware_spec_compiler.model_gateway.base import ModelRequest
from hardware_spec_compiler.model_gateway.mock import MockModelGateway
from hardware_spec_compiler.normalization.document import normalize_document
from hardware_spec_compiler.orchestration.graph import AgenticExtractionStateMachine


@pytest.mark.asyncio
async def test_agentic_state_machine_classifies_sections_with_mock_gateway(tmp_path) -> None:
    source = tmp_path / "dma.txt"
    source.write_text("1 Architecture\nDMA architecture text.\n", encoding="utf-8")
    document = normalize_document(TextDocumentAdapter().parse(source))
    document_ast = DocumentASTBuilder().build(document)
    state_machine = AgenticExtractionStateMachine(
        MockModelGateway(handlers={"structure_agent": _classify_architecture})
    )

    result = await state_machine.run("run-1", document_ast)

    assert result.section_classifications.classifications[0].label.value == "ARCHITECTURE"
    assert result.agent_runs[0].agent_name == "structure_agent"


def _classify_architecture(request: ModelRequest) -> dict[str, object]:
    return {
        "classifications": [
            {
                "section_id": request.input_payload["section_id"],
                "label": "ARCHITECTURE",
                "confidence": 0.91,
                "rationale": "architecture section title",
            }
        ]
    }
