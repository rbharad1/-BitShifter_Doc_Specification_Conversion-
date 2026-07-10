from pathlib import Path

import pytest
from pydantic import ValidationError

from hardware_spec_compiler.ir.models import (
    DocumentMetadata,
    HardwareEntity,
    HardwareRelationship,
    HardwareSpecIR,
    SourceReference,
    VerificationStatus,
)
from hardware_spec_compiler.ir.serialization import read_ir, write_ir
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType


def source_ref() -> SourceReference:
    return SourceReference(
        document_id="doc-1",
        section_path=["Architecture"],
        paragraph_index=0,
        evidence_text="DMA Controller transfers data to SRAM.",
        source_hash="abc123",
    )


def document() -> DocumentMetadata:
    return DocumentMetadata(
        id="doc-1",
        title="DMA Spec",
        source_format="txt",
        source_hash="abc123",
        page_count=0,
    )


def entity(entity_id: str, name: str) -> HardwareEntity:
    return HardwareEntity(
        id=entity_id,
        type=EntityType.MODULE,
        name=name,
        canonical_name=name,
        source_refs=[source_ref()],
        confidence=0.95,
        verification_status=VerificationStatus.VERIFIED,
    )


def test_ir_round_trips_json(tmp_path: Path) -> None:
    dma = entity("ent-dma", "DMA Controller")
    sram = entity("ent-sram", "SRAM")
    relationship = HardwareRelationship(
        id="rel-1",
        source_id=dma.id,
        relation_type=RelationshipType.TRANSFERS_TO,
        target_id=sram.id,
        source_refs=[source_ref()],
        confidence=0.9,
        verification_status=VerificationStatus.VERIFIED,
    )
    ir = HardwareSpecIR(document=document(), entities=[dma, sram], relationships=[relationship])

    path = tmp_path / "hardware_spec.json"
    write_ir(ir, path)

    loaded = read_ir(path)
    assert loaded == ir


def test_relationship_endpoint_validation_rejects_missing_entity() -> None:
    dma = entity("ent-dma", "DMA Controller")
    relationship = HardwareRelationship(
        id="rel-1",
        source_id=dma.id,
        relation_type=RelationshipType.TRANSFERS_TO,
        target_id="missing",
        source_refs=[source_ref()],
        confidence=0.9,
        verification_status=VerificationStatus.VERIFIED,
    )

    with pytest.raises(ValidationError, match="relationships reference missing entity IDs"):
        HardwareSpecIR(document=document(), entities=[dma], relationships=[relationship])


def test_duplicate_entity_ids_are_rejected() -> None:
    with pytest.raises(ValidationError, match="entity IDs must be unique"):
        HardwareSpecIR(
            document=document(),
            entities=[entity("ent-dma", "DMA Controller"), entity("ent-dma", "DMA")],
        )
