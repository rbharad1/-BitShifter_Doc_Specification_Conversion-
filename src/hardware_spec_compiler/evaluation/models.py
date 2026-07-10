"""Typed gold annotations and evaluation report models."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.ir.models import DiagramType, NormativeStrength, SourceReference
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType


class EvaluationBaseModel(BaseModel):
    """Strict base model for evaluation contracts."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)


class GoldSection(EvaluationBaseModel):
    """Expected document section."""

    title: str = Field(min_length=1)
    level: int = Field(ge=0)
    parent_title: str | None = None
    source_refs: list[SourceReference] = Field(default_factory=list)


class GoldEntity(EvaluationBaseModel):
    """Expected hardware entity."""

    name: str = Field(min_length=1)
    type: EntityType
    attributes: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    source_refs: list[SourceReference] = Field(default_factory=list)


class GoldRelationship(EvaluationBaseModel):
    """Expected hardware relationship by entity name."""

    source_name: str = Field(min_length=1)
    relation_type: RelationshipType
    target_name: str = Field(min_length=1)
    source_refs: list[SourceReference] = Field(default_factory=list)


class GoldRequirement(EvaluationBaseModel):
    """Expected hardware requirement."""

    text: str = Field(min_length=1)
    normative_strength: NormativeStrength
    requirement_identifier: str | None = None
    source_refs: list[SourceReference] = Field(default_factory=list)


class GoldDiagramEdge(EvaluationBaseModel):
    """Expected diagram edge."""

    diagram_type: DiagramType
    source_name: str = Field(min_length=1)
    relation_type: RelationshipType
    target_name: str = Field(min_length=1)


class GoldAnnotation(EvaluationBaseModel):
    """Gold annotation file for one source document."""

    document_id: str = Field(min_length=1)
    sections: list[GoldSection] = Field(default_factory=list)
    entities: list[GoldEntity] = Field(default_factory=list)
    relationships: list[GoldRelationship] = Field(default_factory=list)
    requirements: list[GoldRequirement] = Field(default_factory=list)
    diagram_edges: list[GoldDiagramEdge] = Field(default_factory=list)


class MetricScore(EvaluationBaseModel):
    """Precision/recall/F1 score for one component."""

    component: str = Field(min_length=1)
    expected_count: int = Field(ge=0)
    actual_count: int = Field(ge=0)
    true_positive_count: int = Field(ge=0)
    false_positives: list[str] = Field(default_factory=list)
    false_negatives: list[str] = Field(default_factory=list)
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    f1: float = Field(ge=0.0, le=1.0)


class EvaluationReport(EvaluationBaseModel):
    """Full evaluation result for one IR/gold pair."""

    run_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    component_scores: dict[str, MetricScore] = Field(default_factory=dict)
    overall_f1: float = Field(ge=0.0, le=1.0)
    notes: list[str] = Field(default_factory=list)


class RegressionDelta(EvaluationBaseModel):
    """Difference between current and baseline metric values."""

    component: str = Field(min_length=1)
    baseline_f1: float = Field(ge=0.0, le=1.0)
    current_f1: float = Field(ge=0.0, le=1.0)
    delta_f1: float
    status: str = Field(min_length=1)


class RegressionComparison(EvaluationBaseModel):
    """Regression comparison between two evaluation reports."""

    baseline_run_id: str = Field(min_length=1)
    current_run_id: str = Field(min_length=1)
    deltas: list[RegressionDelta] = Field(default_factory=list)
    regressed_components: list[str] = Field(default_factory=list)
