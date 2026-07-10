from hardware_spec_compiler.config.settings import CompilerConfig
from hardware_spec_compiler.orchestration.state import (
    PIPELINE_ORDER,
    CompilationStatus,
    PipelineStage,
    StageStatus,
)
from hardware_spec_compiler.pipeline.compiler import HardwareSpecCompiler


def test_phase_five_compiler_writes_section_classifications(tmp_path) -> None:
    source = tmp_path / "example.txt"
    source.write_text("1 Overview\nDMA Controller uses AWADDR[39:0] at 0x1000.\n", encoding="utf-8")
    compiler = HardwareSpecCompiler(CompilerConfig(output_dir=tmp_path, _env_file=None))

    result = compiler.compile(source)

    assert result.status == CompilationStatus.PARTIAL_SUCCESS
    assert result.output_directory.exists()
    assert (result.output_directory / "diagrams" / "subsystems").is_dir()
    assert (result.output_directory / "intermediate").is_dir()
    assert (result.output_directory / "rendered").is_dir()
    assert (result.output_directory / "intermediate" / "normalized_document.json").is_file()
    assert (result.output_directory / "intermediate" / "document_ast.json").is_file()
    assert (result.output_directory / "intermediate" / "deterministic_extraction.json").is_file()
    assert (result.output_directory / "intermediate" / "section_classifications.json").is_file()
    assert (result.output_directory / "intermediate" / "agent_runs.json").is_file()
    assert (result.output_directory / "intermediate" / "resolved_entities.json").is_file()
    assert (result.output_directory / "intermediate" / "verification_results.json").is_file()
    assert (result.output_directory / "intermediate" / "candidate_ir.json").is_file()
    assert (result.output_directory / "intermediate" / "diagram_plan.json").is_file()
    assert (result.output_directory / "hardware_spec.json").is_file()
    assert (result.output_directory / "structured_markdown.md").is_file()
    assert (result.output_directory / "diagrams" / "architecture.mmd").is_file()
    assert (result.output_directory / "diagrams" / "data_flow.mmd").is_file()
    assert (result.output_directory / "diagrams" / "dependency.mmd").is_file()
    assert (result.output_directory / "validation_report.json").is_file()
    assert result.verified_ir is not None
    assert len(result.verified_ir.diagrams) == 3
    assert result.validation_report["issue_count"] == 0
    assert [stage.stage for stage in result.stages] == list(PIPELINE_ORDER)
    ingest_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.INGEST_DOCUMENT
    )
    normalize_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.NORMALIZE_DOCUMENT
    )
    ast_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.BUILD_DOCUMENT_AST
    )
    extraction_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.EXTRACT_SPECIALIZED_TABLES
    )
    classification_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.CLASSIFY_SECTIONS
    )
    resolution_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.RESOLVE_ENTITIES
    )
    verification_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.VERIFY_CANDIDATES
    )
    ir_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.BUILD_HARDWARE_IR
    )
    validation_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.VALIDATE_HARDWARE_IR
    )
    diagram_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.PLAN_DIAGRAMS
    )
    output_stage = next(
        stage for stage in result.stages if stage.stage == PipelineStage.GENERATE_OUTPUTS
    )
    assert ingest_stage.status == StageStatus.SUCCEEDED
    assert normalize_stage.status == StageStatus.SUCCEEDED
    assert ast_stage.status == StageStatus.SUCCEEDED
    assert extraction_stage.status == StageStatus.SUCCEEDED
    assert classification_stage.status == StageStatus.SUCCEEDED
    assert resolution_stage.status == StageStatus.SUCCEEDED
    assert verification_stage.status == StageStatus.SUCCEEDED
    assert ir_stage.status == StageStatus.SUCCEEDED
    assert validation_stage.status == StageStatus.SUCCEEDED
    assert diagram_stage.status == StageStatus.SUCCEEDED
    assert output_stage.status == StageStatus.SUCCEEDED
