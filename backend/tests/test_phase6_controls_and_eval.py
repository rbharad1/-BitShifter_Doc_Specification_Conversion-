from pathlib import Path

from app.config import PipelineConfig
from app.evaluation import run_golden_set
from app.output.generators import OutputGenerator
from app.pipeline.service import PipelineService


def _sample_payload() -> bytes:
    return b"""
HSIE PHASE6 SAMPLE

1 Overview
DMA controller uses AXI and interrupt logic.

2 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control register

3 Signal Table
Signal | Direction | Type | Reset | Description
irq | output | logic | 0 | Interrupt line
""".strip()


def test_phase6_stage_toggles_disable_hybrid_stages() -> None:
    result = PipelineService().compile("phase6.txt", _sample_payload())
    generator = OutputGenerator()

    disabled_config = PipelineConfig(
        runtime_mode="hybrid",
        llm_provider="copilot_cli",
        llm_provider_enabled=True,
        llm_model="gpt-5",
        llm_timeout_seconds=5,
        llm_max_retries=1,
        llm_stub_mode=False,
        llm_copilot_cli_command="copilot",
        llm_force_deterministic=False,
        llm_stage_discovery_enabled=False,
        llm_stage_worker_enabled=False,
        llm_stage_relationship_enabled=False,
        llm_stage_validator_enabled=False,
        llm_stage_refinement_enabled=False,
    )

    generator.discovery_engine.config = disabled_config
    generator.worker_agent.config = disabled_config
    generator.relationship_resolver.config = disabled_config
    generator.validator_agent.config = disabled_config
    generator.output_refinement_engine.config = disabled_config

    outputs = generator.generate_all(result)

    assert outputs["discovery"]["llm_status"] == "disabled"
    assert outputs["worker_summary"]["status"] == "disabled"
    assert outputs["validator_review"]["status"] == "disabled"
    assert outputs["output_refinement"]["markdown"]["status"] == "disabled"


def test_phase6_golden_set_evaluation_gate() -> None:
    golden_path = Path(__file__).resolve().parents[1] / "evaluation" / "golden_set.json"
    report = run_golden_set(golden_path)

    assert report["evaluation_version"]
    assert report["evaluated_documents"] >= 1
    assert report["status"] in {"pass", "fail"}
    assert "overall_score" in report
    assert "evaluation_protocol" in report
    assert "thresholds" in report["evaluation_protocol"]
    assert "scorecards" in report
    assert "split_summary" in report
    assert "dev" in report["split_summary"]
    assert "unseen" in report["split_summary"]
