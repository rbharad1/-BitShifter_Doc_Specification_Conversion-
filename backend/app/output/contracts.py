from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from app.versioning import OUTPUT_SCHEMA_VERSION


class CanonicalSourceMetadata(BaseModel):
    filename: str
    source_format: str
    page_count: int
    title: str | None = None
    author: str | None = None
    subject: str | None = None
    keywords: str | None = None
    created: str | None = None
    modified: str | None = None


class CanonicalCompilerMetadata(BaseModel):
    hir_schema_version: str = Field(min_length=1)
    output_schema_version: str = Field(min_length=1)
    parser_pack_version: str = Field(min_length=1)
    rule_pack_version: str = Field(min_length=1)


class CanonicalRunMetadata(BaseModel):
    run_id: str = Field(min_length=1)
    compiled_at: str = Field(min_length=1)
    parser_pack_version: str = Field(min_length=1)
    rule_pack_version: str = Field(min_length=1)
    runtime_mode: str = Field(min_length=1)
    llm_provider: str = Field(min_length=1)
    llm_provider_enabled: bool
    llm_model: str = Field(min_length=1)
    llm_copilot_cli_command: str = Field(min_length=1)
    llm_timeout_seconds: int
    llm_max_retries: int
    llm_force_deterministic: bool = False
    llm_stage_flags: dict[str, bool] = Field(default_factory=dict)
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)
    llm_calls: list[dict[str, Any]] = Field(default_factory=list)


class CanonicalProvenance(BaseModel):
    source_object_ids: list[str] = Field(default_factory=list)
    page_span: list[int] = Field(default_factory=list)
    extraction_method: str = Field(min_length=1)
    confidence: float = 1.0


class CanonicalRegisterEntry(BaseModel):
    name: str
    address: str | None = None
    offset: str | None = None
    reset: str | None = None
    access: str | None = None
    description: str | None = None
    provenance: CanonicalProvenance


class CanonicalTimingConstraint(BaseModel):
    name: str
    minimum: str | None = None
    typical: str | None = None
    maximum: str | None = None
    units: str | None = None
    description: str | None = None
    provenance: CanonicalProvenance


class CanonicalSignalEntry(BaseModel):
    name: str
    direction: str | None = None
    signal_type: str | None = None
    reset: str | None = None
    description: str | None = None
    provenance: CanonicalProvenance


class CanonicalOutputJSON(BaseModel):
    hir_version: str = Field(min_length=1)
    output_schema_version: str = Field(min_length=1)
    generated_at: str = Field(min_length=1)
    compiler_metadata: CanonicalCompilerMetadata
    run_metadata: CanonicalRunMetadata
    source_metadata: CanonicalSourceMetadata
    statistics: dict[str, Any] = Field(default_factory=dict)
    structure: list[dict[str, Any]] = Field(default_factory=list)
    objects: list[dict[str, Any]] = Field(default_factory=list)
    register_entries: list[CanonicalRegisterEntry] = Field(default_factory=list)
    timing_constraints: list[CanonicalTimingConstraint] = Field(default_factory=list)
    signal_entries: list[CanonicalSignalEntry] = Field(default_factory=list)
    entities: list[dict[str, Any]] = Field(default_factory=list)
    relationships: list[dict[str, Any]] = Field(default_factory=list)
    hardware_knowledge_graph: dict[str, Any] = Field(default_factory=dict)
    discovery_summary: dict[str, Any] = Field(default_factory=dict)
    worker_summary: dict[str, Any] = Field(default_factory=dict)
    relationship_resolution: dict[str, Any] = Field(default_factory=dict)
    quality_validation: dict[str, Any] = Field(default_factory=dict)
    validator_review: dict[str, Any] = Field(default_factory=dict)
    hybrid_observability: dict[str, Any] = Field(default_factory=dict)
    rerun_plan: dict[str, Any] = Field(default_factory=dict)
    rerun_execution_preview: dict[str, Any] = Field(default_factory=dict)
    memory_maps: list[dict[str, Any]] = Field(default_factory=list)
