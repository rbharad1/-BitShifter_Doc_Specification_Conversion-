from app.output.generators import OutputGenerator
from app.pipeline.service import PipelineService


def test_full_pipeline_exposes_hybrid_stage_artifacts() -> None:
    sample = b"""
HSIE FULL HYBRID SAMPLE

1 Overview
DMA uses AXI and interrupt logic.

2 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control register

3 Signal Table
Signal | Direction | Type | Reset | Description
irq | output | logic | 0 | Interrupt line
""".strip()

    result = PipelineService().compile("full_hybrid.txt", sample)
    outputs = OutputGenerator().generate_all(result)

    assert outputs["discovery"]["llm_status"] in {"not_used", "stubbed", "success", "fallback", "invalid_llm_payload"}
    assert "modules" in outputs["worker_summary"]
    assert "resolved_hints" in outputs["relationship_resolution"]
    assert "review" in outputs["validator_review"]
    assert "markdown" in outputs["output_refinement"]
    assert "mermaid" in outputs["output_refinement"]
