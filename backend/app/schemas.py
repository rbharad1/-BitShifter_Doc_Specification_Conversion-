from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SourceFormat(str, Enum):
    pdf = "pdf"
    docx = "docx"
    txt = "txt"


class BlockKind(str, Enum):
    text = "text"
    table = "table"
    image = "image"
    caption = "caption"


class ObjectKind(str, Enum):
    heading = "heading"
    paragraph = "paragraph"
    register_table = "register_table"
    timing_table = "timing_table"
    signal_table = "signal_table"
    memory_map = "memory_map"
    image = "image"
    block_diagram = "block_diagram"
    caption = "caption"
    equation = "equation"
    list = "list"
    boilerplate = "boilerplate"
    unknown = "unknown"


class BoundingBox(BaseModel):
    x0: float = 0.0
    y0: float = 0.0
    x1: float = 0.0
    y1: float = 0.0


class RawBlock(BaseModel):
    id: str
    kind: BlockKind
    page: int
    text: str = ""
    bbox: BoundingBox = Field(default_factory=BoundingBox)
    font_sizes: list[float] = Field(default_factory=list)
    style_name: str | None = None
    line_number: int | None = None
    rows: list[list[str]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RawPage(BaseModel):
    number: int
    width: float = 0.0
    height: float = 0.0
    blocks: list[RawBlock] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    filename: str
    source_format: SourceFormat
    page_count: int = 0
    title: str | None = None
    author: str | None = None
    subject: str | None = None
    keywords: str | None = None
    created: str | None = None
    modified: str | None = None


class RawDocument(BaseModel):
    metadata: DocumentMetadata
    pages: list[RawPage] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class StructureNode(BaseModel):
    id: str
    title: str
    level: int
    page_start: int
    page_end: int
    parent_id: str | None = None
    children: list[str] = Field(default_factory=list)
    heading_block_id: str | None = None
    section_path: list[str] = Field(default_factory=list)


class StructureAnalysisResult(BaseModel):
    root_id: str
    nodes: list[StructureNode] = Field(default_factory=list)
    block_to_section: dict[str, str] = Field(default_factory=dict)


class SemanticObject(BaseModel):
    id: str
    kind: ObjectKind
    block_id: str
    page: int
    section_id: str
    section_path: list[str] = Field(default_factory=list)
    content: str = ""
    raw_content: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 1.0


class IndexedObjectRecord(BaseModel):
    object_id: str
    kind: str
    page: int
    section_id: str
    section_path: list[str] = Field(default_factory=list)
    parent_section_id: str | None = None
    content_preview: str = ""
    keywords: list[str] = Field(default_factory=list)


class ObjectIndexSnapshot(BaseModel):
    index_version: str = "1.0.0"
    retrieval_mode: str = "deterministic_keyword"
    total_objects: int = 0
    records: list[IndexedObjectRecord] = Field(default_factory=list)
    section_to_object_ids: dict[str, list[str]] = Field(default_factory=dict)


class RetrievalHit(BaseModel):
    object_id: str
    kind: str
    page: int
    section_id: str
    section_path: list[str] = Field(default_factory=list)
    score: float = 0.0
    matched_terms: list[str] = Field(default_factory=list)
    snippet: str = ""


class HIRProvenance(BaseModel):
    source_object_ids: list[str] = Field(default_factory=list)
    page_span: list[int] = Field(default_factory=list)
    extraction_method: str = "deterministic_rule"
    confidence: float = 1.0


class RegisterEntry(BaseModel):
    name: str
    address: str | None = None
    offset: str | None = None
    reset: str | None = None
    access: str | None = None
    description: str | None = None
    provenance: HIRProvenance = Field(default_factory=HIRProvenance)


class TimingConstraint(BaseModel):
    name: str
    minimum: str | None = None
    typical: str | None = None
    maximum: str | None = None
    units: str | None = None
    description: str | None = None
    provenance: HIRProvenance = Field(default_factory=HIRProvenance)


class SignalEntry(BaseModel):
    name: str
    direction: str | None = None
    signal_type: str | None = None
    reset: str | None = None
    description: str | None = None
    provenance: HIRProvenance = Field(default_factory=HIRProvenance)


class HardwareEntity(BaseModel):
    id: str
    name: str
    canonical_name: str
    entity_type: str
    aliases: list[str] = Field(default_factory=list)
    confidence: float = 1.0
    mentions: int = 0
    source_object_ids: list[str] = Field(default_factory=list)
    page_span: list[int] = Field(default_factory=list)
    extraction_method: str = "deterministic_dictionary"


class HardwareRelationship(BaseModel):
    id: str
    source_entity_id: str
    target_entity_id: str
    relation_type: str
    confidence: float = 1.0
    source_object_ids: list[str] = Field(default_factory=list)
    page_span: list[int] = Field(default_factory=list)
    extraction_method: str = "deterministic_pattern"


class RunMetadata(BaseModel):
    run_id: str = ""
    compiled_at: str = ""
    parser_pack_version: str = ""
    rule_pack_version: str = ""
    runtime_mode: str = "deterministic"
    llm_provider: str = "copilot_cli"
    llm_provider_enabled: bool = False
    llm_model: str = ""
    llm_copilot_cli_command: str = ""
    llm_timeout_seconds: int = 0
    llm_max_retries: int = 0
    llm_force_deterministic: bool = False
    llm_stage_flags: dict[str, bool] = Field(default_factory=dict)
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)
    llm_calls: list[dict[str, Any]] = Field(default_factory=list)


class HardwareIR(BaseModel):
    document_metadata: DocumentMetadata
    structure: list[StructureNode] = Field(default_factory=list)
    objects: list[SemanticObject] = Field(default_factory=list)
    register_entries: list[RegisterEntry] = Field(default_factory=list)
    timing_constraints: list[TimingConstraint] = Field(default_factory=list)
    signal_entries: list[SignalEntry] = Field(default_factory=list)
    entities: list[HardwareEntity] = Field(default_factory=list)
    relationships: list[HardwareRelationship] = Field(default_factory=list)
    compiler_metadata: dict[str, Any] = Field(default_factory=dict)
    run_metadata: RunMetadata = Field(default_factory=RunMetadata)
    memory_maps: list[dict[str, Any]] = Field(default_factory=list)
    boilerplate: list[str] = Field(default_factory=list)
    statistics: dict[str, Any] = Field(default_factory=dict)


class CompilationResult(BaseModel):
    raw_document: RawDocument
    structure: StructureAnalysisResult
    semantic_objects: list[SemanticObject]
    hir: HardwareIR
    object_index: ObjectIndexSnapshot = Field(default_factory=ObjectIndexSnapshot)
