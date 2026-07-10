from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter
from hardware_spec_compiler.ir.models import SourceReference
from hardware_spec_compiler.validation.evidence import EvidenceValidator


def test_evidence_validator_accepts_existing_source_quote(tmp_path) -> None:
    source = tmp_path / "dma.txt"
    source.write_text("1 Overview\nThe DMA Controller transfers data.\n", encoding="utf-8")
    document = TextDocumentAdapter().parse(source)
    source_ref = SourceReference(
        document_id=document.document_id,
        line_start=2,
        line_end=2,
        evidence_text="The DMA Controller transfers data.",
        source_hash=document.content_hash,
    )

    result = EvidenceValidator().validate_source_reference(document, source_ref)

    assert result.is_valid
    assert result.errors == []


def test_evidence_validator_rejects_missing_quote(tmp_path) -> None:
    source = tmp_path / "dma.txt"
    source.write_text("1 Overview\nThe DMA Controller transfers data.\n", encoding="utf-8")
    document = TextDocumentAdapter().parse(source)
    source_ref = SourceReference(
        document_id=document.document_id,
        evidence_text="The GPU transfers data.",
        source_hash=document.content_hash,
    )

    result = EvidenceValidator().validate_source_reference(document, source_ref)

    assert not result.is_valid
    assert "source reference evidence_text was not found in normalized document" in result.errors
