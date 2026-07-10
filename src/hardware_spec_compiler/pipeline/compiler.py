"""Public compiler API spine."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.agents.models import SectionLabel
from hardware_spec_compiler.ast.builder import DocumentASTBuilder
from hardware_spec_compiler.candidate_store.repository import CandidateRepository
from hardware_spec_compiler.config.settings import CompilerConfig
from hardware_spec_compiler.exceptions import HardwareSpecCompilerError
from hardware_spec_compiler.extraction.hardware import DeterministicHardwareExtractor
from hardware_spec_compiler.ingestion import default_adapter_registry
from hardware_spec_compiler.ir.builder import HardwareIRBuilder
from hardware_spec_compiler.ir.models import HardwareSpecIR, ProcessingMetadata
from hardware_spec_compiler.model_gateway.base import ModelRequest
from hardware_spec_compiler.model_gateway.mock import MockModelGateway
from hardware_spec_compiler.normalization.document import normalize_document
from hardware_spec_compiler.orchestration.graph import AgenticExtractionStateMachine
from hardware_spec_compiler.orchestration.state import (
    PIPELINE_ORDER,
    CompilationStatus,
    PipelineStage,
    StageExecution,
    StageStatus,
)
from hardware_spec_compiler.outputs.diagrams import plan_diagrams, render_mermaid
from hardware_spec_compiler.outputs.markdown import render_structured_markdown
from hardware_spec_compiler.pipeline.run_artifacts import RunArtifactManager
from hardware_spec_compiler.pipeline.run_index import RunIndex
from hardware_spec_compiler.resolution.entity_resolver import EntityResolver
from hardware_spec_compiler.validation.candidates import CandidateVerificationService
from hardware_spec_compiler.validation.clocks_resets import validate_clocks_resets
from hardware_spec_compiler.validation.graph import validate_graph
from hardware_spec_compiler.validation.registers import validate_registers
from hardware_spec_compiler.validation.requirements import validate_requirements
from hardware_spec_compiler.validation.signals import validate_signals


class CompilationResult(BaseModel):
    """Public result returned by compiler entry points."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    run_id: str = Field(min_length=1)
    verified_ir: HardwareSpecIR | None = None
    validation_report: dict[str, object] = Field(default_factory=dict)
    output_directory: Path
    processing_metadata: ProcessingMetadata = Field(default_factory=ProcessingMetadata)
    status: CompilationStatus
    warnings: list[str] = Field(default_factory=list)
    stages: list[StageExecution] = Field(default_factory=list)


class HardwareSpecCompiler:
    """Compiler entry point.

    Phase 1 establishes contracts and artifact layout. Document compilation is implemented by
    subsequent phases through the same public API.
    """

    def __init__(self, config: CompilerConfig | None = None) -> None:
        self.config = config or CompilerConfig()
        self.artifacts = RunArtifactManager(self.config.output_dir)
        self.run_index = RunIndex(self.config.output_dir)
        self.adapters = default_adapter_registry()
        self.ast_builder = DocumentASTBuilder()
        self.deterministic_extractor = DeterministicHardwareExtractor()
        self.entity_resolver = EntityResolver()
        self.candidate_verifier = CandidateVerificationService()
        self.ir_builder = HardwareIRBuilder()
        self.agentic_state_machine = AgenticExtractionStateMachine(
            MockModelGateway(handlers={"structure_agent": _mock_structure_agent}),
            temperature=self.config.llm_temperature,
            max_retries=self.config.llm_max_retries,
        )

    def compile(self, source_path: str | Path) -> CompilationResult:
        """Synchronously compile a source document.

        Phase 2 ingests supported documents and persists `normalized_document.json`.
        Later phases continue from this intermediate artifact.
        """

        path = Path(source_path)
        run_id = uuid4().hex
        run_dir = self.artifacts.create_run_directory(run_id)
        stages = [StageExecution(stage=stage) for stage in PIPELINE_ORDER]
        ingest_stage = _stage(stages, PipelineStage.INGEST_DOCUMENT)
        ingest_stage.status = StageStatus.RUNNING
        try:
            normalized_document = self.adapters.parse(path)
            (run_dir / "intermediate" / "normalized_document.json").write_text(
                normalized_document.model_dump_json(indent=2),
                encoding="utf-8",
            )
            ingest_stage.status = StageStatus.SUCCEEDED
            normalize_stage = _stage(stages, PipelineStage.NORMALIZE_DOCUMENT)
            normalize_stage.status = StageStatus.RUNNING
            normalized_document = normalize_document(normalized_document)
            (run_dir / "intermediate" / "normalized_document.json").write_text(
                normalized_document.model_dump_json(indent=2),
                encoding="utf-8",
            )
            normalize_stage.status = StageStatus.SUCCEEDED
            ast_stage = _stage(stages, PipelineStage.BUILD_DOCUMENT_AST)
            ast_stage.status = StageStatus.RUNNING
            document_ast = self.ast_builder.build(normalized_document)
            (run_dir / "intermediate" / "document_ast.json").write_text(
                document_ast.model_dump_json(indent=2),
                encoding="utf-8",
            )
            ast_stage.status = StageStatus.SUCCEEDED
            extraction_stage = _stage(stages, PipelineStage.EXTRACT_SPECIALIZED_TABLES)
            extraction_stage.status = StageStatus.RUNNING
            deterministic_result = self.deterministic_extractor.extract(document_ast)
            (run_dir / "intermediate" / "deterministic_extraction.json").write_text(
                deterministic_result.model_dump_json(indent=2),
                encoding="utf-8",
            )
            extraction_stage.status = StageStatus.SUCCEEDED
            classify_stage = _stage(stages, PipelineStage.CLASSIFY_SECTIONS)
            classify_stage.status = StageStatus.RUNNING
            agentic_result = asyncio.run(self.agentic_state_machine.run(run_id, document_ast))
            (run_dir / "intermediate" / "section_classifications.json").write_text(
                agentic_result.section_classifications.model_dump_json(indent=2),
                encoding="utf-8",
            )
            (run_dir / "intermediate" / "agent_runs.json").write_text(
                agentic_result.model_dump_json(indent=2),
                encoding="utf-8",
            )
            classify_stage.status = StageStatus.SUCCEEDED
            entity_stage = _stage(stages, PipelineStage.EXTRACT_ENTITIES)
            entity_stage.status = StageStatus.SKIPPED
            entity_stage.failure_status = CompilationStatus.NOT_IMPLEMENTED.value
            entity_stage.message = "Entity agent extraction is implemented after classification."
            repository = CandidateRepository()
            resolution_stage = _stage(stages, PipelineStage.RESOLVE_ENTITIES)
            resolution_stage.status = StageStatus.RUNNING
            resolved_entities = self.entity_resolver.resolve(repository.entities())
            (run_dir / "intermediate" / "resolved_entities.json").write_text(
                "[" + ",".join(entity.model_dump_json() for entity in resolved_entities) + "]",
                encoding="utf-8",
            )
            resolution_stage.status = StageStatus.SUCCEEDED
            verification_stage = _stage(stages, PipelineStage.VERIFY_CANDIDATES)
            verification_stage.status = StageStatus.RUNNING
            verification_results: list[dict[str, object]] = []
            (run_dir / "intermediate" / "verification_results.json").write_text(
                "[]",
                encoding="utf-8",
            )
            verification_stage.status = StageStatus.SUCCEEDED
            ir_stage = _stage(stages, PipelineStage.BUILD_HARDWARE_IR)
            ir_stage.status = StageStatus.RUNNING
            candidate_ir = self.ir_builder.build(
                normalized_document,
                document_ast,
                resolved_entities,
                repository.entities(),
                repository.relationships(),
                ProcessingMetadata(model_name=self.config.llm_model),
            )
            (run_dir / "intermediate" / "candidate_ir.json").write_text(
                candidate_ir.model_dump_json(indent=2),
                encoding="utf-8",
            )
            (run_dir / "hardware_spec.json").write_text(
                candidate_ir.model_dump_json(indent=2),
                encoding="utf-8",
            )
            ir_stage.status = StageStatus.SUCCEEDED
            validation_stage = _stage(stages, PipelineStage.VALIDATE_HARDWARE_IR)
            validation_stage.status = StageStatus.RUNNING
            validation_issues = [
                *validate_registers(deterministic_result.registers),
                *validate_signals(deterministic_result.signals),
                *validate_clocks_resets(deterministic_result.clocks, deterministic_result.resets),
                *validate_requirements(deterministic_result.requirements),
                *validate_graph(candidate_ir),
            ]
            validated_ir = candidate_ir.model_copy(update={"validation_issues": validation_issues})
            validation_report = {
                "issue_count": len(validation_issues),
                "issues": [issue.model_dump(mode="json") for issue in validation_issues],
            }
            (run_dir / "validation_report.json").write_text(
                json.dumps(validation_report, indent=2),
                encoding="utf-8",
            )
            validation_stage.status = StageStatus.SUCCEEDED
            diagram_stage = _stage(stages, PipelineStage.PLAN_DIAGRAMS)
            diagram_stage.status = StageStatus.RUNNING
            diagrams = plan_diagrams(validated_ir)
            final_ir = validated_ir.model_copy(update={"diagrams": diagrams})
            (run_dir / "intermediate" / "diagram_plan.json").write_text(
                json.dumps([diagram.model_dump(mode="json") for diagram in diagrams], indent=2),
                encoding="utf-8",
            )
            diagram_stage.status = StageStatus.SUCCEEDED
            output_stage = _stage(stages, PipelineStage.GENERATE_OUTPUTS)
            output_stage.status = StageStatus.RUNNING
            mermaid_diagrams = {
                diagram.id: render_mermaid(final_ir, diagram) for diagram in diagrams
            }
            for diagram_id, mermaid in mermaid_diagrams.items():
                (run_dir / "diagrams" / f"{diagram_id}.mmd").write_text(
                    mermaid,
                    encoding="utf-8",
                )
            (run_dir / "structured_markdown.md").write_text(
                render_structured_markdown(final_ir, mermaid_diagrams),
                encoding="utf-8",
            )
            (run_dir / "hardware_spec.json").write_text(
                final_ir.model_dump_json(indent=2),
                encoding="utf-8",
            )
            output_stage.status = StageStatus.SUCCEEDED
            metadata = ProcessingMetadata(
                model_name=self.config.llm_model,
                warnings=[
                    "Compilation stopped after Phase 8 deterministic output generation.",
                    (
                        f"Candidate counts: {repository.all_counts()}; "
                        f"verification results: {len(verification_results)}."
                    ),
                ],
                failed_stages=[PipelineStage.FINALIZE_RUN.value],
            )
            result = CompilationResult(
                run_id=run_id,
                verified_ir=final_ir,
                validation_report=validation_report,
                output_directory=run_dir,
                processing_metadata=metadata,
                status=CompilationStatus.PARTIAL_SUCCESS,
                warnings=metadata.warnings,
                stages=stages,
            )
            self.run_index.record_run(
                result.run_id, result.status, result.output_directory, result.warnings
            )
            return result
        except HardwareSpecCompilerError as exc:
            ingest_stage.status = StageStatus.FAILED
            ingest_stage.error_code = exc.__class__.__name__
            ingest_stage.message = str(exc)
            metadata = ProcessingMetadata(
                model_name=self.config.llm_model,
                warnings=[str(exc)],
                failed_stages=[PipelineStage.INGEST_DOCUMENT.value],
            )
            result = CompilationResult(
                run_id=run_id,
                output_directory=run_dir,
                processing_metadata=metadata,
                status=CompilationStatus.FAILED,
                warnings=metadata.warnings,
                stages=stages,
            )
            self.run_index.record_run(
                result.run_id, result.status, result.output_directory, result.warnings
            )
            return result

    async def compile_async(self, source_path: str | Path) -> CompilationResult:
        """Asynchronously compile a source document."""

        return self.compile(source_path)


def _stage(stages: list[StageExecution], stage: PipelineStage) -> StageExecution:
    for execution in stages:
        if execution.stage == stage:
            return execution
    raise ValueError(f"Unknown pipeline stage: {stage}")


def _mock_structure_agent(request: ModelRequest) -> dict[str, object]:
    text = (
        f"{request.input_payload.get('section_title') or ''} "
        f"{request.input_payload.get('section_text') or ''}"
    ).lower()
    label = _classify_text(text)
    return {
        "classifications": [
            {
                "section_id": request.input_payload["section_id"],
                "label": label.value,
                "confidence": 0.75,
                "rationale": "deterministic mock classification for local execution",
            }
        ]
    }


def _classify_text(text: str) -> SectionLabel:
    keyword_map: tuple[tuple[SectionLabel, tuple[str, ...]], ...] = (
        (SectionLabel.REGISTER, ("register", "field", "offset")),
        (SectionLabel.CLOCK_RESET, ("clock", "reset", "clk")),
        (SectionLabel.INTERFACE, ("interface", "port", "axi", "apb")),
        (SectionLabel.DATA_FLOW, ("data flow", "transfers", "reads", "writes")),
        (SectionLabel.MEMORY_MAP, ("memory map", "address map", "region")),
        (SectionLabel.REQUIREMENT, ("shall", "must", "should", "req-")),
        (SectionLabel.ARCHITECTURE, ("architecture", "subsystem", "module", "block")),
    )
    for label, keywords in keyword_map:
        if any(keyword in text for keyword in keywords):
            return label
    return SectionLabel.OTHER
