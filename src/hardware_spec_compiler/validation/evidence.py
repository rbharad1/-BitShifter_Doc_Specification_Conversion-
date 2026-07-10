"""Source-reference and evidence-text validation."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.ingestion.models import NormalizedDocument
from hardware_spec_compiler.ir.models import SourceReference


class EvidenceValidationResult(BaseModel):
    """Result of validating candidate provenance against a normalized document."""

    model_config = ConfigDict(extra="forbid")

    is_valid: bool
    errors: list[str] = Field(default_factory=list)


class EvidenceValidator:
    """Validate that source references and evidence text exist in source artifacts."""

    def validate_source_reference(
        self, document: NormalizedDocument, source_ref: SourceReference
    ) -> EvidenceValidationResult:
        """Validate document identity, hash, logical location, and evidence text."""

        errors: list[str] = []
        if source_ref.document_id != document.document_id:
            errors.append("source reference document_id does not match normalized document")
        if source_ref.source_hash != document.content_hash:
            errors.append("source reference hash does not match normalized document")
        if source_ref.page_number is not None and not any(
            page.page_number == source_ref.page_number for page in document.pages
        ):
            errors.append("source reference page_number does not exist")
        if source_ref.paragraph_index is not None and not any(
            paragraph.location.paragraph_index == source_ref.paragraph_index
            for paragraph in document.paragraphs
        ):
            errors.append("source reference paragraph_index does not exist")
        if source_ref.table_id is not None and not any(
            table.id == source_ref.table_id for table in document.tables
        ):
            errors.append("source reference table_id does not exist")
        if not self.evidence_exists(document, source_ref.evidence_text):
            errors.append("source reference evidence_text was not found in normalized document")
        return EvidenceValidationResult(is_valid=not errors, errors=errors)

    def validate_candidate_evidence(
        self, document: NormalizedDocument, source_refs: list[SourceReference], evidence_quote: str
    ) -> EvidenceValidationResult:
        """Validate every source reference and ensure the candidate quote is grounded."""

        errors: list[str] = []
        for source_ref in source_refs:
            result = self.validate_source_reference(document, source_ref)
            errors.extend(result.errors)
            quote_matches_ref = (
                evidence_quote in source_ref.evidence_text
                or source_ref.evidence_text in evidence_quote
            )
            if not quote_matches_ref:
                errors.append(
                    "candidate evidence_quote does not match source reference evidence_text"
                )
        if not self.evidence_exists(document, evidence_quote):
            errors.append("candidate evidence_quote was not found in normalized document")
        return EvidenceValidationResult(is_valid=not errors, errors=errors)

    @staticmethod
    def evidence_exists(document: NormalizedDocument, evidence_text: str) -> bool:
        """Return whether evidence text appears in raw/normalized text or table cells."""

        needle = _normalize_for_match(evidence_text)
        haystacks = [document.raw_text, document.normalized_text]
        haystacks.extend(paragraph.raw_text for paragraph in document.paragraphs)
        haystacks.extend(paragraph.normalized_text for paragraph in document.paragraphs)
        haystacks.extend(block.raw_text for block in document.text_blocks)
        haystacks.extend(block.normalized_text for block in document.text_blocks)
        for table in document.tables:
            haystacks.extend(cell.raw_text for cell in table.cells)
            haystacks.extend(cell.normalized_text for cell in table.cells)
        return any(needle in _normalize_for_match(haystack) for haystack in haystacks)


def _normalize_for_match(text: str) -> str:
    return " ".join(text.casefold().split())
