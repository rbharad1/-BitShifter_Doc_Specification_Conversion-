"""Typed contracts shared by specialist extraction agents."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.ir.models import (
    DiagramSpecification,
    SourceReference,
    VerificationStatus,
)
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType


class SectionLabel(StrEnum):
    """Allowed section classification labels."""

    OVERVIEW = "OVERVIEW"
    ARCHITECTURE = "ARCHITECTURE"
    MODULE = "MODULE"
    INTERFACE = "INTERFACE"
    REGISTER = "REGISTER"
    CLOCK_RESET = "CLOCK_RESET"
    DATA_FLOW = "DATA_FLOW"
    MEMORY_MAP = "MEMORY_MAP"
    REQUIREMENT = "REQUIREMENT"
    CONSTRAINT = "CONSTRAINT"
    BEHAVIOR = "BEHAVIOR"
    ERROR_HANDLING = "ERROR_HANDLING"
    OTHER = "OTHER"


class AgentInput(BaseModel):
    """Common input payload for section-scoped agents."""

    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    section_id: str = Field(min_length=1)
    section_title: str | None = None
    section_text: str = ""
    source_node_ids: list[str] = Field(default_factory=list)


class SectionClassification(BaseModel):
    """Typed section classification result."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    section_id: str = Field(min_length=1)
    label: SectionLabel
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str | None = None


class SectionClassificationOutput(BaseModel):
    """Structure agent output contract."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    classifications: list[SectionClassification] = Field(default_factory=list)


class AgentRunRecord(BaseModel):
    """Serializable audit record for one agent invocation."""

    model_config = ConfigDict(extra="forbid")

    agent_name: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    section_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    output_count: int = Field(ge=0)


class CandidateEntityFact(BaseModel):
    """Typed entity fact proposed by a specialist agent."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    entity_type: EntityType
    name: str = Field(min_length=1)
    description: str | None = None
    aliases: list[str] = Field(default_factory=list)
    evidence_quote: str = Field(min_length=1)
    source_ref: SourceReference
    confidence: float = Field(ge=0.0, le=1.0)


class EntityExtractionOutput(BaseModel):
    """Hardware entity agent output contract."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    entities: list[CandidateEntityFact] = Field(default_factory=list)


class CandidateRelationshipFact(BaseModel):
    """Typed relationship fact proposed by a specialist agent."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    source_entity: str = Field(min_length=1)
    relation_type: RelationshipType
    target_entity: str = Field(min_length=1)
    evidence_quote: str = Field(min_length=1)
    source_ref: SourceReference
    confidence: float = Field(ge=0.0, le=1.0)


class RelationshipExtractionOutput(BaseModel):
    """Relationship agent output contract."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    relationships: list[CandidateRelationshipFact] = Field(default_factory=list)


class RequirementExtractionOutput(BaseModel):
    """Requirement and constraint agent output contract."""

    model_config = ConfigDict(extra="forbid")

    requirements: list[dict[str, str]] = Field(default_factory=list)
    constraints: list[dict[str, str]] = Field(default_factory=list)


class VerificationDecision(BaseModel):
    """Verification agent decision for one candidate fact."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    candidate_id: str = Field(min_length=1)
    status: VerificationStatus
    rationale: str = Field(min_length=1)


class VerificationOutput(BaseModel):
    """Verification agent output contract."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    decisions: list[VerificationDecision] = Field(default_factory=list)


class DiagramPlanningOutput(BaseModel):
    """Diagram planning agent output contract."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    diagrams: list[DiagramSpecification] = Field(default_factory=list)
