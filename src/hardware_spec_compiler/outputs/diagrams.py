"""Deterministic diagram planning and Mermaid rendering."""

from __future__ import annotations

import re

from hardware_spec_compiler.ir.models import (
    DiagramEdge,
    DiagramSpecification,
    DiagramType,
    HardwareSpecIR,
)
from hardware_spec_compiler.ontology.relationship_types import (
    ARCHITECTURE_RELATIONSHIPS,
    DATA_FLOW_RELATIONSHIPS,
    DEPENDENCY_RELATIONSHIPS,
    RelationshipType,
)


def plan_diagrams(ir: HardwareSpecIR) -> list[DiagramSpecification]:
    """Plan deterministic architecture, data-flow, and dependency diagrams from IR."""

    return [
        _diagram(
            ir,
            diagram_id="architecture",
            diagram_type=DiagramType.ARCHITECTURE,
            title="Architecture",
            relationship_types=ARCHITECTURE_RELATIONSHIPS,
            include_all_entities=True,
        ),
        _diagram(
            ir,
            diagram_id="data_flow",
            diagram_type=DiagramType.DATA_FLOW,
            title="Data Flow",
            relationship_types=DATA_FLOW_RELATIONSHIPS,
            include_all_entities=False,
        ),
        _diagram(
            ir,
            diagram_id="dependency",
            diagram_type=DiagramType.DEPENDENCY,
            title="Dependency",
            relationship_types=DEPENDENCY_RELATIONSHIPS,
            include_all_entities=False,
        ),
    ]


def render_mermaid(ir: HardwareSpecIR, diagram: DiagramSpecification) -> str:
    """Render a Mermaid flowchart from a structured diagram specification."""

    entity_by_id = {entity.id: entity for entity in ir.entities}
    lines = ["flowchart TD", f"  %% {diagram.title}"]
    for node_id in diagram.node_ids:
        entity = entity_by_id.get(node_id)
        label = entity.name if entity is not None else node_id
        lines.append(f'  {_mermaid_id(node_id)}["{_escape_label(label)}"]')
    for edge in diagram.edges:
        label = edge.label or edge.relation_type.value
        lines.append(
            f"  {_mermaid_id(edge.source_id)} --|{_escape_label(label)}| "
            f"{_mermaid_id(edge.target_id)}"
        )
    return "\n".join(lines) + "\n"


def _diagram(
    ir: HardwareSpecIR,
    diagram_id: str,
    diagram_type: DiagramType,
    title: str,
    relationship_types: frozenset[RelationshipType],
    include_all_entities: bool,
) -> DiagramSpecification:
    relationships = [
        relationship
        for relationship in ir.relationships
        if relationship.relation_type in relationship_types
    ]
    edge_node_ids = {
        node_id
        for relationship in relationships
        for node_id in (relationship.source_id, relationship.target_id)
    }
    node_ids = [
        entity.id for entity in ir.entities if include_all_entities or entity.id in edge_node_ids
    ]
    return DiagramSpecification(
        id=diagram_id,
        diagram_type=diagram_type,
        title=title,
        node_ids=node_ids,
        edges=[
            DiagramEdge(
                source_id=relationship.source_id,
                target_id=relationship.target_id,
                relation_type=relationship.relation_type,
                label=relationship.relation_type.value,
            )
            for relationship in relationships
        ],
        source_relationship_ids=[relationship.id for relationship in relationships],
    )


def _mermaid_id(raw_id: str) -> str:
    node_id = re.sub(r"[^A-Za-z0-9_]", "_", raw_id)
    return node_id if not node_id[:1].isdigit() else f"n_{node_id}"


def _escape_label(label: str) -> str:
    return label.replace('"', "'").replace("|", "/")
