"""Versioned canonical Hardware Specification IR models."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType

SCHEMA_VERSION: Final[Literal["1.0"]] = "1.0"


class VerificationStatus(StrEnum):
    """Allowed verification states for committed IR facts."""

    VERIFIED = "VERIFIED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    UNRESOLVED_REFERENCE = "UNRESOLVED_REFERENCE"
    VALIDATION_FAILED = "VALIDATION_FAILED"


class ValidationSeverity(StrEnum):
    """Validation issue severity."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class DiagramType(StrEnum):
    """Supported deterministic diagram types."""

    ARCHITECTURE = "architecture"
    DATA_FLOW = "data_flow"
    DEPENDENCY = "dependency"


class NormativeStrength(StrEnum):
    """Recognized requirement language."""

    MUST = "must"
    SHALL = "shall"
    SHOULD = "should"
    MAY = "may"
    UNSPECIFIED = "unspecified"


class IRBaseModel(BaseModel):
    """Base model with strict validation and deterministic JSON serialization."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True, use_enum_values=False)


class DocumentMetadata(IRBaseModel):
    """Metadata identifying the source document and parser."""

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    source_format: Literal["pdf", "docx", "txt"]
    source_hash: str = Field(min_length=1)
    page_count: int = Field(ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    parser_version: str = Field(default="1.0", min_length=1)


class BoundingBox(IRBaseModel):
    """Source coordinate box for page-based formats."""

    x0: float
    y0: float
    x1: float
    y1: float

    @model_validator(mode="after")
    def validate_bounds(self) -> BoundingBox:
        """Ensure the box has non-negative area."""

        if self.x1 < self.x0 or self.y1 < self.y0:
            raise ValueError("bounding box end coordinates must be greater than starts")
        return self


class SourceReference(IRBaseModel):
    """Exact provenance for an extracted fact."""

    document_id: str = Field(min_length=1)
    page_number: int | None = Field(default=None, ge=1)
    section_path: list[str] = Field(default_factory=list)
    paragraph_index: int | None = Field(default=None, ge=0)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    table_id: str | None = None
    row_index: int | None = Field(default=None, ge=0)
    column_name: str | None = None
    bounding_box: BoundingBox | None = None
    evidence_text: str = Field(min_length=1)
    source_hash: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_line_range(self) -> SourceReference:
        """Require line ranges to be ordered when both ends are present."""

        if (
            self.line_start is not None
            and self.line_end is not None
            and self.line_end < self.line_start
        ):
            raise ValueError("line_end must be greater than or equal to line_start")
        return self


class SectionNode(IRBaseModel):
    """Hierarchical section in the document AST and final IR."""

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    level: int = Field(ge=0)
    section_type: str = Field(min_length=1)
    parent_id: str | None = None
    child_ids: list[str] = Field(default_factory=list)
    summary: str | None = None
    source_refs: list[SourceReference] = Field(default_factory=list)


class HardwareEntity(IRBaseModel):
    """Verified hardware entity."""

    id: str = Field(min_length=1)
    type: EntityType
    name: str = Field(min_length=1)
    canonical_name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    parent_id: str | None = None
    source_refs: list[SourceReference] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    verification_status: VerificationStatus


class HardwareRelationship(IRBaseModel):
    """Verified relationship between two hardware entities."""

    id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    relation_type: RelationshipType
    target_id: str = Field(min_length=1)
    attributes: dict[str, Any] = Field(default_factory=dict)
    source_refs: list[SourceReference] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    verification_status: VerificationStatus


class HardwareRequirement(IRBaseModel):
    """Verified requirement extracted from source text."""

    id: str = Field(min_length=1)
    requirement_identifier: str | None = None
    text: str = Field(min_length=1)
    normative_strength: NormativeStrength
    applies_to_entity_ids: list[str] = Field(default_factory=list)
    source_refs: list[SourceReference] = Field(min_length=1)
    verification_status: VerificationStatus


class HardwareConstraint(IRBaseModel):
    """Verified hardware constraint."""

    id: str = Field(min_length=1)
    constraint_type: str = Field(min_length=1)
    expression: str = Field(min_length=1)
    normalized_value: str | int | float | None = None
    unit: str | None = None
    applies_to_entity_ids: list[str] = Field(default_factory=list)
    source_refs: list[SourceReference] = Field(min_length=1)
    verification_status: VerificationStatus


class ValidationIssue(IRBaseModel):
    """Validation issue emitted by deterministic or verification gates."""

    id: str = Field(min_length=1)
    severity: ValidationSeverity
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    entity_ids: list[str] = Field(default_factory=list)
    relationship_ids: list[str] = Field(default_factory=list)
    source_refs: list[SourceReference] = Field(default_factory=list)
    suggested_action: str | None = None


class DiagramEdge(IRBaseModel):
    """Structured graph edge for deterministic Mermaid rendering."""

    source_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    relation_type: RelationshipType
    label: str | None = None


class DiagramSpecification(IRBaseModel):
    """Structured diagram plan, intentionally separate from Mermaid syntax."""

    id: str = Field(min_length=1)
    diagram_type: DiagramType
    title: str = Field(min_length=1)
    node_ids: list[str] = Field(default_factory=list)
    edges: list[DiagramEdge] = Field(default_factory=list)
    grouping: dict[str, list[str]] = Field(default_factory=dict)
    source_relationship_ids: list[str] = Field(default_factory=list)


class ProcessingMetadata(IRBaseModel):
    """Pipeline metadata for observability and debugging."""

    pipeline_version: str = Field(default="0.1.0", min_length=1)
    model_name: str | None = None
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    processing_time: float = Field(default=0.0, ge=0.0)
    warnings: list[str] = Field(default_factory=list)
    failed_stages: list[str] = Field(default_factory=list)


class HardwareSpecIR(IRBaseModel):
    """Canonical Hardware Specification IR."""

    schema_version: Literal["1.0"] = SCHEMA_VERSION
    document: DocumentMetadata
    sections: list[SectionNode] = Field(default_factory=list)
    entities: list[HardwareEntity] = Field(default_factory=list)
    relationships: list[HardwareRelationship] = Field(default_factory=list)
    requirements: list[HardwareRequirement] = Field(default_factory=list)
    constraints: list[HardwareConstraint] = Field(default_factory=list)
    diagrams: list[DiagramSpecification] = Field(default_factory=list)
    validation_issues: list[ValidationIssue] = Field(default_factory=list)
    processing_metadata: ProcessingMetadata = Field(default_factory=ProcessingMetadata)

    @field_validator("entities")
    @classmethod
    def validate_unique_entity_ids(cls, entities: list[HardwareEntity]) -> list[HardwareEntity]:
        """Reject duplicate entity IDs at the schema boundary."""

        ids = [entity.id for entity in entities]
        if len(ids) != len(set(ids)):
            raise ValueError("entity IDs must be unique")
        return entities

    @field_validator("relationships")
    @classmethod
    def validate_unique_relationship_ids(
        cls, relationships: list[HardwareRelationship]
    ) -> list[HardwareRelationship]:
        """Reject duplicate relationship IDs at the schema boundary."""

        ids = [relationship.id for relationship in relationships]
        if len(ids) != len(set(ids)):
            raise ValueError("relationship IDs must be unique")
        return relationships

    @model_validator(mode="after")
    def validate_relationship_endpoints(self) -> HardwareSpecIR:
        """Ensure committed relationships reference committed entity IDs."""

        entity_ids = {entity.id for entity in self.entities}
        missing = [
            relationship.id
            for relationship in self.relationships
            if relationship.source_id not in entity_ids or relationship.target_id not in entity_ids
        ]
        if missing:
            raise ValueError(f"relationships reference missing entity IDs: {missing}")
        return self
