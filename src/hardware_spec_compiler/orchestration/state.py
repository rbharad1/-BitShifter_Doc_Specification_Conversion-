"""Explicit compiler stage state definitions."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class PipelineStage(StrEnum):
    """Required compiler stages in execution order."""

    INGEST_DOCUMENT = "INGEST_DOCUMENT"
    NORMALIZE_DOCUMENT = "NORMALIZE_DOCUMENT"
    BUILD_DOCUMENT_AST = "BUILD_DOCUMENT_AST"
    CLASSIFY_SECTIONS = "CLASSIFY_SECTIONS"
    EXTRACT_ENTITIES = "EXTRACT_ENTITIES"
    EXTRACT_SPECIALIZED_TABLES = "EXTRACT_SPECIALIZED_TABLES"
    EXTRACT_RELATIONSHIPS = "EXTRACT_RELATIONSHIPS"
    RESOLVE_ENTITIES = "RESOLVE_ENTITIES"
    VERIFY_CANDIDATES = "VERIFY_CANDIDATES"
    BUILD_HARDWARE_IR = "BUILD_HARDWARE_IR"
    VALIDATE_HARDWARE_IR = "VALIDATE_HARDWARE_IR"
    PLAN_DIAGRAMS = "PLAN_DIAGRAMS"
    GENERATE_OUTPUTS = "GENERATE_OUTPUTS"
    FINALIZE_RUN = "FINALIZE_RUN"


class StageStatus(StrEnum):
    """Execution status for a pipeline stage."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class CompilationStatus(StrEnum):
    """Overall compilation run status."""

    SUCCESS = "SUCCESS"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    FAILED = "FAILED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class StageExecution(BaseModel):
    """Typed execution record for one pipeline stage."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    stage: PipelineStage
    status: StageStatus = StageStatus.PENDING
    retry_count: int = Field(default=0, ge=0)
    max_retries: int = Field(default=2, ge=0)
    duration_seconds: float = Field(default=0.0, ge=0.0)
    failure_status: str | None = None
    error_code: str | None = None
    message: str | None = None


PIPELINE_ORDER: tuple[PipelineStage, ...] = tuple(PipelineStage)
