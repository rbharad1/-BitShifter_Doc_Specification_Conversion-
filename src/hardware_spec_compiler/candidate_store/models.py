"""Candidate fact lifecycle models."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.ir.models import SourceReference, VerificationStatus
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType


class CandidateState(StrEnum):
    """Lifecycle states for AI or deterministic candidate facts."""

    PROPOSED = "PROPOSED"
    SCHEMA_VALID = "SCHEMA_VALID"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    VERIFICATION_REQUIRED = "VERIFICATION_REQUIRED"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    CONFLICTED = "CONFLICTED"
    UNRESOLVED = "UNRESOLVED"
    SUPERSEDED = "SUPERSEDED"


class CandidateBase(BaseModel):
    """Common metadata for candidate facts before IR commit."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True, use_enum_values=False)

    id: str = Field(min_length=1)
    state: CandidateState = CandidateState.PROPOSED
    source_refs: list[SourceReference] = Field(min_length=1)
    evidence_quote: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    producer: Literal["deterministic", "agent", "hybrid"]
    validation_errors: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus | None = None


class CandidateEntity(CandidateBase):
    """Candidate hardware entity proposed by extraction."""

    entity_type: EntityType
    name: str = Field(min_length=1)
    description: str | None = None
    aliases: list[str] = Field(default_factory=list)
    attributes: dict[str, Any] = Field(default_factory=dict)
    parent_id: str | None = None


class CandidateRelationship(CandidateBase):
    """Candidate relationship between existing or resolvable entities."""

    source_entity_ref: str = Field(min_length=1)
    relationship_type: RelationshipType
    target_entity_ref: str = Field(min_length=1)
    direction: Literal["source_to_target"] = "source_to_target"
    attributes: dict[str, Any] = Field(default_factory=dict)


class CandidateRequirement(CandidateBase):
    """Candidate requirement statement."""

    requirement_identifier: str | None = None
    text: str = Field(min_length=1)
    normative_strength: str = Field(min_length=1)
    applies_to_entity_refs: list[str] = Field(default_factory=list)


class CandidateConstraint(CandidateBase):
    """Candidate hardware constraint."""

    constraint_type: str = Field(min_length=1)
    expression: str = Field(min_length=1)
    normalized_value: str | int | float | None = None
    unit: str | None = None
    applies_to_entity_refs: list[str] = Field(default_factory=list)
