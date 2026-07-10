"""Deterministic graph validation rules."""

from __future__ import annotations

from hardware_spec_compiler.ir.models import HardwareSpecIR, ValidationIssue, ValidationSeverity
from hardware_spec_compiler.ontology.relationship_types import RelationshipType


def validate_graph(ir: HardwareSpecIR) -> list[ValidationIssue]:
    """Validate relationship endpoints, types, duplicates, and self-dependencies."""

    issues: list[ValidationIssue] = []
    entity_ids = {entity.id for entity in ir.entities}
    relationship_ids: set[str] = set()
    for relationship in ir.relationships:
        if relationship.id in relationship_ids:
            issues.append(
                _issue(
                    "GRAPH_DUPLICATE_RELATIONSHIP_ID",
                    f"Duplicate relationship ID {relationship.id}",
                )
            )
        relationship_ids.add(relationship.id)
        if relationship.source_id not in entity_ids:
            issues.append(
                _issue("GRAPH_MISSING_SOURCE", f"Missing source entity {relationship.source_id}")
            )
        if relationship.target_id not in entity_ids:
            issues.append(
                _issue("GRAPH_MISSING_TARGET", f"Missing target entity {relationship.target_id}")
            )
        if relationship.relation_type not in set(RelationshipType):
            issues.append(
                _issue(
                    "GRAPH_INVALID_RELATIONSHIP_TYPE",
                    f"Invalid relationship type {relationship.relation_type}",
                )
            )
        if (
            relationship.source_id == relationship.target_id
            and relationship.relation_type == RelationshipType.DEPENDS_ON
        ):
            issues.append(
                _issue("GRAPH_SELF_DEPENDENCY", f"Self dependency on {relationship.source_id}")
            )
    return issues


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        id=f"issue-{code.lower()}",
        severity=ValidationSeverity.ERROR,
        code=code,
        message=message,
        suggested_action="Review graph relationships and entity resolution.",
    )
