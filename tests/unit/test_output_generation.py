from hardware_spec_compiler.ir.models import (
    DocumentMetadata,
    HardwareEntity,
    HardwareRelationship,
    HardwareSpecIR,
    SourceReference,
    VerificationStatus,
)
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType
from hardware_spec_compiler.outputs.diagrams import plan_diagrams, render_mermaid
from hardware_spec_compiler.outputs.markdown import render_structured_markdown


def test_plan_diagrams_filters_relationships_by_diagram_type() -> None:
    ir = _ir()

    diagrams = {diagram.id: diagram for diagram in plan_diagrams(ir)}

    assert diagrams["architecture"].source_relationship_ids == ["rel-contains"]
    assert diagrams["data_flow"].source_relationship_ids == ["rel-flow"]
    assert diagrams["dependency"].source_relationship_ids == ["rel-depends"]


def test_mermaid_and_markdown_render_from_ir() -> None:
    ir = _ir()
    architecture = plan_diagrams(ir)[0]

    mermaid = render_mermaid(ir, architecture)
    markdown = render_structured_markdown(ir, {architecture.id: mermaid})

    assert "flowchart TD" in mermaid
    assert 'ent_dma["DMA"]' in mermaid
    assert "ent_soc --|contains| ent_dma" in mermaid
    assert "# Demo Spec" in markdown
    assert "## Entities" in markdown
    assert "```mermaid" in markdown


def _ir() -> HardwareSpecIR:
    source_ref = SourceReference(
        document_id="doc-1",
        line_start=1,
        line_end=1,
        evidence_text="SoC contains DMA and DMA transfers to SRAM.",
        source_hash="hash",
    )
    soc = _entity("ent-soc", "SoC", EntityType.CHIP, source_ref)
    dma = _entity("ent-dma", "DMA", EntityType.MODULE, source_ref)
    sram = _entity("ent-sram", "SRAM", EntityType.MEMORY, source_ref)
    return HardwareSpecIR(
        document=DocumentMetadata(
            id="doc-1",
            title="Demo Spec",
            source_format="txt",
            source_hash="hash",
            page_count=0,
        ),
        entities=[soc, dma, sram],
        relationships=[
            _relationship("rel-contains", soc.id, RelationshipType.CONTAINS, dma.id, source_ref),
            _relationship("rel-flow", dma.id, RelationshipType.TRANSFERS_TO, sram.id, source_ref),
            _relationship("rel-depends", dma.id, RelationshipType.DEPENDS_ON, soc.id, source_ref),
        ],
    )


def _entity(
    entity_id: str, name: str, entity_type: EntityType, source_ref: SourceReference
) -> HardwareEntity:
    return HardwareEntity(
        id=entity_id,
        type=entity_type,
        name=name,
        canonical_name=name,
        source_refs=[source_ref],
        confidence=1.0,
        verification_status=VerificationStatus.VERIFIED,
    )


def _relationship(
    relationship_id: str,
    source_id: str,
    relationship_type: RelationshipType,
    target_id: str,
    source_ref: SourceReference,
) -> HardwareRelationship:
    return HardwareRelationship(
        id=relationship_id,
        source_id=source_id,
        relation_type=relationship_type,
        target_id=target_id,
        source_refs=[source_ref],
        confidence=1.0,
        verification_status=VerificationStatus.VERIFIED,
    )
