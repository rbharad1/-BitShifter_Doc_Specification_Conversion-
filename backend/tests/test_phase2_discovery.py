from app.config import PipelineConfig
from app.llm_gateway import LLMCallRecord, LLMResponse, LLMResponsePayload
from app.output.generators import OutputGenerator
from app.pipeline.service import PipelineService


def _sample_payload() -> bytes:
    return b"""
HSIE DISCOVERY SAMPLE

1 Overview
DMA controller uses AXI interface.

2 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control register
""".strip()


def test_phase2_discovery_deterministic_default() -> None:
    result = PipelineService().compile("discovery.txt", _sample_payload())
    outputs = OutputGenerator().generate_all(result)

    assert outputs["discovery"]["llm_status"] == "not_used"
    assert outputs["json"]["run_metadata"]["llm_calls"] == []


def test_phase2_discovery_llm_success(monkeypatch) -> None:
    service = PipelineService()
    result = service.compile("discovery.txt", _sample_payload())

    generator = OutputGenerator()
    generator.discovery_engine.config = PipelineConfig(
        runtime_mode="hybrid",
        llm_provider="copilot_cli",
        llm_provider_enabled=True,
        llm_model="gpt-5",
        llm_timeout_seconds=30,
        llm_max_retries=2,
        llm_stub_mode=False,
        llm_copilot_cli_command="copilot",
    )

    def fake_generate(_request):
        return LLMResponse(
            content=LLMResponsePayload(
                status="success",
                stage_name="discovery_agent",
                prompt_version="v1",
                provider="copilot_cli",
                model="gpt-5",
                result={
                    "document_type": "hybrid hardware specification",
                    "important_modules": ["dma", "axi"],
                    "relationships": ["dma uses axi"],
                    "task_priority": ["Extract DMA", "Extract AXI"],
                },
                error=None,
            ),
            record=LLMCallRecord(
                request_id="req-1",
                stage_name="discovery_agent",
                prompt_version="v1",
                provider="copilot_cli",
                model="gpt-5",
                runtime_mode="hybrid",
                latency_ms=3.2,
                token_estimate=128,
                status="success",
                attempts=1,
                timeout_seconds=30,
                command="copilot",
                prompt_fingerprint="abc123def4567890",
                prompt_characters=42,
                error=None,
                created_at="2026-07-11T00:00:00Z",
            ),
        )

    monkeypatch.setattr(generator.discovery_engine.llm_gateway, "generate", fake_generate)

    outputs = generator.generate_all(result)

    assert outputs["discovery"]["llm_status"] == "success"
    assert outputs["discovery"]["document_type"] == "hybrid hardware specification"
    assert outputs["json"]["run_metadata"]["llm_calls"]
