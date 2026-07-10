from hardware_spec_compiler.ast.builder import DocumentASTBuilder
from hardware_spec_compiler.candidate_store.models import (
    CandidateEntity,
    CandidateRelationship,
    CandidateState,
)
from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter
from hardware_spec_compiler.ir.builder import HardwareIRBuilder
from hardware_spec_compiler.ir.models import SourceReference, VerificationStatus
from hardware_spec_compiler.normalization.document import normalize_document
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType
from hardware_spec_compiler.resolution.entity_resolver import EntityResolver


def test_ir_builder_commits_only_verified_entities_and_relationships(tmp_path) -> None:
    source = tmp_path / "dma.txt"
    source.write_text("1 Architecture\nDMA Controller transfers data to SRAM.\n", encoding="utf-8")
    document = normalize_document(TextDocumentAdapter().parse(source))
    document_ast = DocumentASTBuilder().build(document)
    source_ref = SourceReference(
        document_id=document.document_id,
        line_start=2,
        line_end=2,
        evidence_text="DMA Controller transfers data to SRAM.",
        source_hash=document.content_hash,
    )
    dma = _verified_entity("cand-dma", "DMA Controller", source_ref)
    sram = _verified_entity("cand-sram", "SRAM", source_ref)
    unresolved = CandidateEntity(
        id="cand-gpu",
        entity_type=EntityType.MODULE,
        name="GPU",
        source_refs=[source_ref],
        evidence_quote="DMA Controller transfers data to SRAM.",
        confidence=0.4,
        producer="agent",
    )
    relationship = CandidateRelationship(
        id="dma-to-sram",
        source_entity_ref="DMA Controller",
        relationship_type=RelationshipType.TRANSFERS_TO,
        target_entity_ref="SRAM",
        source_refs=[source_ref],
        evidence_quote="DMA Controller transfers data to SRAM.",
        confidence=0.9,
        producer="agent",
        state=CandidateState.VERIFIED,
        verification_status=VerificationStatus.VERIFIED,
    )
    resolved = EntityResolver().resolve([dma, sram, unresolved])

    ir = HardwareIRBuilder().build(
        document, document_ast, resolved, [dma, sram, unresolved], [relationship]
    )

    assert [entity.name for entity in ir.entities] == ["DMA Controller", "SRAM"]
    assert len(ir.relationships) == 1
    assert ir.relationships[0].relation_type == RelationshipType.TRANSFERS_TO
    assert ir.sections[0].title == "Architecture"


def _verified_entity(candidate_id: str, name: str, source_ref: SourceReference) -> CandidateEntity:
    return CandidateEntity(
        id=candidate_id,
        entity_type=EntityType.MODULE,
        name=name,
        source_refs=[source_ref],
        evidence_quote="DMA Controller transfers data to SRAM.",
        confidence=0.9,
        producer="agent",
        state=CandidateState.VERIFIED,
        verification_status=VerificationStatus.VERIFIED,
    )
