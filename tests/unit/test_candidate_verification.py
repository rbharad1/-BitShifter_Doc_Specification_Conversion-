from hardware_spec_compiler.candidate_store.models import (
    CandidateEntity,
    CandidateRelationship,
    CandidateState,
)
from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter
from hardware_spec_compiler.ir.models import SourceReference, VerificationStatus
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType
from hardware_spec_compiler.resolution.entity_resolver import EntityResolver
from hardware_spec_compiler.validation.candidates import CandidateVerificationService


def test_candidate_verification_marks_grounded_entity_verified(tmp_path) -> None:
    document = _document(tmp_path)
    source_ref = _source_ref(document)
    candidate = CandidateEntity(
        id="cand-dma",
        entity_type=EntityType.MODULE,
        name="DMA Controller",
        source_refs=[source_ref],
        evidence_quote="DMA Controller transfers data to SRAM.",
        confidence=0.9,
        producer="agent",
    )

    result = CandidateVerificationService().verify_entity(document, candidate)

    assert result.state == CandidateState.VERIFIED
    assert result.verification_status == VerificationStatus.VERIFIED
    assert candidate.state == CandidateState.VERIFIED


def test_candidate_verification_marks_ungrounded_entity_validation_failed(tmp_path) -> None:
    document = _document(tmp_path)
    source_ref = SourceReference(
        document_id=document.document_id,
        evidence_text="GPU transfers data to SRAM.",
        source_hash=document.content_hash,
    )
    candidate = CandidateEntity(
        id="cand-gpu",
        entity_type=EntityType.MODULE,
        name="GPU",
        source_refs=[source_ref],
        evidence_quote="GPU transfers data to SRAM.",
        confidence=0.9,
        producer="agent",
    )

    result = CandidateVerificationService().verify_entity(document, candidate)

    assert result.state == CandidateState.VALIDATION_FAILED
    assert result.verification_status == VerificationStatus.VALIDATION_FAILED


def test_candidate_verification_marks_relationship_unresolved_when_endpoint_missing(
    tmp_path,
) -> None:
    document = _document(tmp_path)
    source_ref = _source_ref(document)
    dma = CandidateEntity(
        id="cand-dma",
        entity_type=EntityType.MODULE,
        name="DMA Controller",
        source_refs=[source_ref],
        evidence_quote="DMA Controller transfers data to SRAM.",
        confidence=0.9,
        producer="agent",
    )
    resolved = EntityResolver().resolve([dma])
    relationship = CandidateRelationship(
        id="rel-1",
        source_entity_ref="DMA Controller",
        relationship_type=RelationshipType.TRANSFERS_TO,
        target_entity_ref="SRAM",
        source_refs=[source_ref],
        evidence_quote="DMA Controller transfers data to SRAM.",
        confidence=0.8,
        producer="agent",
    )

    result = CandidateVerificationService().verify_relationship(document, relationship, resolved)

    assert result.state == CandidateState.UNRESOLVED
    assert result.verification_status == VerificationStatus.UNRESOLVED_REFERENCE


def _document(tmp_path):
    source = tmp_path / "dma.txt"
    source.write_text("1 Overview\nDMA Controller transfers data to SRAM.\n", encoding="utf-8")
    return TextDocumentAdapter().parse(source)


def _source_ref(document) -> SourceReference:
    return SourceReference(
        document_id=document.document_id,
        line_start=2,
        line_end=2,
        evidence_text="DMA Controller transfers data to SRAM.",
        source_hash=document.content_hash,
    )
