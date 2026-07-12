from app.pipeline.service import PipelineService


def test_phase0_run_metadata_contains_llm_controls() -> None:
    sample = b"""
HSIE PHASE0 SAMPLE

1 Overview
DMA uses AXI.
""".strip()

    result = PipelineService().compile("phase0.txt", sample)
    run_metadata = result.hir.run_metadata

    assert run_metadata.run_id
    assert run_metadata.runtime_mode
    assert run_metadata.llm_provider
    assert run_metadata.llm_model
    assert isinstance(run_metadata.llm_provider_enabled, bool)
    assert run_metadata.stage_timings_ms
    assert run_metadata.llm_calls == []


def test_phase0_llm_gateway_stub_records_call() -> None:
    service = PipelineService()
    run_metadata: dict[str, object] = {"llm_calls": []}

    payload = service.call_llm_stage(
        run_metadata=run_metadata,
        stage_name="discovery_agent",
        prompt="Summarize this document tree.",
        prompt_version="v1",
    )

    assert payload["status"] == "stubbed"
    assert payload["stage_name"] == "discovery_agent"
    assert run_metadata["llm_calls"]
    call_record = run_metadata["llm_calls"][0]
    assert call_record["stage_name"] == "discovery_agent"
    assert call_record["status"] == "stubbed"
    assert call_record["provider"]
    assert call_record["model"]
    assert call_record["prompt_fingerprint"]
    assert call_record["prompt_characters"] > 0
