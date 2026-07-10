"""Named orchestration node helpers for future pipeline expansion."""

from hardware_spec_compiler.orchestration.state import PipelineStage

AGENTIC_EXTRACTION_STAGES: tuple[PipelineStage, ...] = (
    PipelineStage.CLASSIFY_SECTIONS,
    PipelineStage.EXTRACT_ENTITIES,
    PipelineStage.EXTRACT_RELATIONSHIPS,
)
