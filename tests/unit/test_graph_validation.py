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
from hardware_spec_compiler.validation.graph import validate_graph


def test_graph_validation_detects_self_dependency() -> None:
    source_ref = SourceReference(
        document_id="doc-1",
        evidence_text="DMA depends on DMA.",
        source_hash="hash",
    )
    entity = HardwareEntity(
        id="ent-dma",
        type=EntityType.MODULE,
        name="DMA",
        canonical_name="DMA",
        source_refs=[source_ref],
        confidence=1.0,
        verification_status=VerificationStatus.VERIFIED,
    )
    relationship = HardwareRelationship(
        id="rel-1",
        source_id="ent-dma",
        relation_type=RelationshipType.DEPENDS_ON,
        target_id="ent-dma",
        source_refs=[source_ref],
        confidence=1.0,
        verification_status=VerificationStatus.VERIFIED,
    )
    ir = HardwareSpecIR(
        document=DocumentMetadata(
            id="doc-1",
            title="Spec",
            source_format="txt",
            source_hash="hash",
            page_count=0,
        ),
        entities=[entity],
        relationships=[relationship],
    )

    issues = validate_graph(ir)

    assert [issue.code for issue in issues] == ["GRAPH_SELF_DEPENDENCY"]
