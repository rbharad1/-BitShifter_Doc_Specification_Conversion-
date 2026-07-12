from app.output.generators import OutputGenerator
from app.pipeline.service import PipelineService


def test_output_generator_emits_phase9_artifacts() -> None:
    sample = b"""
HSIE DEMO DOCUMENT

1 Overview
Controller uses DMA and AXI.

2 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control register

3 Signal Table
Signal | Direction | Type | Reset | Description
dma_req | input | logic | 0 | DMA request
""".strip()

    result = PipelineService().compile("demo.txt", sample)
    outputs = OutputGenerator().generate_all(result)

    assert "json" in outputs
    assert "markdown" in outputs
    assert "mermaid" in outputs
    assert "knowledge_graph" in outputs
    assert "discovery" in outputs
    assert "worker_summary" in outputs
    assert "relationship_resolution" in outputs
    assert "quality_validation" in outputs
    assert "validator_review" in outputs
    assert "rerun_plan" in outputs
    assert "rerun_execution_preview" in outputs
    assert "output_refinement" in outputs
    assert "hybrid_observability" in outputs
    assert "validation_report" in outputs
    assert "hir_version" in outputs["json"]
    assert outputs["json"]["output_schema_version"] == "1.0.0"
    assert "compiler_metadata" in outputs["json"]
    assert outputs["json"]["compiler_metadata"]["hir_schema_version"] == "1.0.0"
    assert outputs["json"]["compiler_metadata"]["output_schema_version"] == "1.0.0"
    assert outputs["json"]["compiler_metadata"]["parser_pack_version"] == "1.0.0"
    assert outputs["json"]["compiler_metadata"]["rule_pack_version"] == "1.0.0"
    assert outputs["json"]["run_metadata"]["run_id"]
    assert outputs["json"]["run_metadata"]["parser_pack_version"] == "1.0.0"
    assert outputs["json"]["run_metadata"]["rule_pack_version"] == "1.0.0"
    assert outputs["json"]["run_metadata"]["stage_timings_ms"]
    assert "source_metadata" in outputs["json"]
    assert "generated_at" in outputs["json"]
    assert "entities" in outputs["json"]
    assert "relationships" in outputs["json"]
    assert "hardware_knowledge_graph" in outputs["json"]
    assert "discovery_summary" in outputs["json"]
    assert "worker_summary" in outputs["json"]
    assert "relationship_resolution" in outputs["json"]
    assert "quality_validation" in outputs["json"]
    assert "validator_review" in outputs["json"]
    assert "hybrid_observability" in outputs["json"]
    assert "rerun_plan" in outputs["json"]
    assert "rerun_execution_preview" in outputs["json"]
    assert outputs["json"]["register_entries"][0]["provenance"]["source_object_ids"]
    assert outputs["json"]["register_entries"][0]["provenance"]["page_span"]
    assert outputs["json"]["register_entries"][0]["provenance"]["extraction_method"]
    assert "## Registers" in outputs["markdown"]
    assert "## Entities" in outputs["markdown"]
    assert "## Relationships" in outputs["markdown"]
    assert "flowchart TD" in outputs["mermaid"]["architecture"]
    assert "graph LR" in outputs["mermaid"]["dependency"]
    assert "flowchart LR" in outputs["mermaid"]["data_flow"]
    assert "flowchart TD" in outputs["mermaid"]["knowledge_graph"]
    assert "nodes" in outputs["knowledge_graph"]
    assert "edges" in outputs["knowledge_graph"]
    assert "document_type" in outputs["discovery"]
    assert "important_modules" in outputs["discovery"]
    assert "task_priority" in outputs["discovery"]
    assert "confidence_score" in outputs["quality_validation"]
    assert "issues" in outputs["quality_validation"]
    assert "rerun_candidates" in outputs["quality_validation"]
    assert "status" in outputs["rerun_plan"]
    assert "plan_items" in outputs["rerun_plan"]
    assert "status" in outputs["rerun_execution_preview"]
    assert "executed_steps" in outputs["rerun_execution_preview"]
    assert "stage_statuses" in outputs["hybrid_observability"]
    assert "call_count" in outputs["hybrid_observability"]
    assert "stage_errors" in outputs["hybrid_observability"]
    assert "recent_errors" in outputs["hybrid_observability"]
    assert outputs["validation_report"]["status"] == "pass"
    assert all(outputs["validation_report"]["checks"].values())


def test_rerun_execution_preview_tracks_plan_for_validation_issues() -> None:
    # This sample intentionally duplicates a register name to trigger
    # deterministic quality validation issues and rerun candidates.
    sample = b"""
HSIE RERUN SAMPLE

1 Overview
Top level includes module top_ctrl depends on dma_core.

2 Register Table
Register | Address | Reset | Access | Description
STATUS | 0x00 | 0x0 | RO | Status register
STATUS | 0x04 | 0x0 | RO | Duplicate status register
""".strip()

    result = PipelineService().compile("rerun_sample.txt", sample)
    outputs = OutputGenerator().generate_all(result)

    assert outputs["quality_validation"]["issues"]
    assert outputs["quality_validation"]["rerun_candidates"]
    issue = outputs["quality_validation"]["issues"][0]
    assert "issue_id" in issue
    assert "issue_type" in issue
    assert "severity" in issue
    assert "affected_hir_paths" in issue
    assert "candidate_object_ids" in issue
    assert "recommended_action" in issue

    candidate = outputs["quality_validation"]["rerun_candidates"][0]
    assert "candidate_id" in candidate
    assert "severity" in candidate
    assert "affected_hir_paths" in candidate
    assert "candidate_object_ids" in candidate
    assert "recommended_action" in candidate

    assert outputs["rerun_plan"]["status"] == "ready"
    assert outputs["rerun_plan"]["plan_items"]
    plan_item = outputs["rerun_plan"]["plan_items"][0]
    assert "candidate_id" in plan_item
    assert "severity" in plan_item
    assert "affected_hir_paths" in plan_item
    assert "candidate_object_ids" in plan_item
    assert "recommended_action" in plan_item

    assert outputs["rerun_execution_preview"]["status"] == "ready"
    assert outputs["rerun_execution_preview"]["planned_steps"] > 0
    assert outputs["rerun_execution_preview"]["previewed_steps"] > 0
    assert outputs["rerun_execution_preview"]["executed_steps"]
    executed_step = outputs["rerun_execution_preview"]["executed_steps"][0]
    assert "candidate_id" in executed_step
    assert "issue_type" in executed_step
    assert "severity" in executed_step
    assert "affected_hir_paths" in executed_step
    assert "candidate_object_ids" in executed_step
    assert "recommended_action" in executed_step
