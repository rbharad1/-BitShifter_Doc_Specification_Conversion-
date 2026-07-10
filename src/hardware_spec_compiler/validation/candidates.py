"""Candidate lifecycle validation and deterministic verification gates."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.candidate_store.models import (
    CandidateEntity,
    CandidateRelationship,
    CandidateState,
)
from hardware_spec_compiler.ingestion.models import NormalizedDocument
from hardware_spec_compiler.ir.models import VerificationStatus
from hardware_spec_compiler.resolution.entity_resolver import ResolvedEntity
from hardware_spec_compiler.validation.evidence import EvidenceValidator


class CandidateVerificationResult(BaseModel):
    """Serializable verification result for one candidate."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    candidate_id: str = Field(min_length=1)
    state: CandidateState
    verification_status: VerificationStatus
    errors: list[str] = Field(default_factory=list)


class CandidateVerificationService:
    """Deterministic candidate gate before facts can enter the final IR."""

    def __init__(self, evidence_validator: EvidenceValidator | None = None) -> None:
        self.evidence_validator = evidence_validator or EvidenceValidator()

    def verify_entity(
        self, document: NormalizedDocument, candidate: CandidateEntity
    ) -> CandidateVerificationResult:
        """Validate source evidence and mark an entity candidate lifecycle state."""

        candidate.state = CandidateState.SCHEMA_VALID
        evidence = self.evidence_validator.validate_candidate_evidence(
            document=document,
            source_refs=candidate.source_refs,
            evidence_quote=candidate.evidence_quote,
        )
        if evidence.is_valid:
            candidate.state = CandidateState.VERIFIED
            candidate.verification_status = VerificationStatus.VERIFIED
            candidate.validation_errors = []
        else:
            candidate.state = CandidateState.VALIDATION_FAILED
            candidate.verification_status = VerificationStatus.VALIDATION_FAILED
            candidate.validation_errors = evidence.errors
        return CandidateVerificationResult(
            candidate_id=candidate.id,
            state=candidate.state,
            verification_status=candidate.verification_status,
            errors=candidate.validation_errors,
        )

    def verify_relationship(
        self,
        document: NormalizedDocument,
        candidate: CandidateRelationship,
        resolved_entities: list[ResolvedEntity],
    ) -> CandidateVerificationResult:
        """Validate evidence and endpoint resolution for a relationship candidate."""

        candidate.state = CandidateState.SCHEMA_VALID
        errors = self.evidence_validator.validate_candidate_evidence(
            document=document,
            source_refs=candidate.source_refs,
            evidence_quote=candidate.evidence_quote,
        ).errors
        known_refs = _known_entity_refs(resolved_entities)
        if candidate.source_entity_ref not in known_refs:
            errors.append("relationship source entity reference is unresolved")
        if candidate.target_entity_ref not in known_refs:
            errors.append("relationship target entity reference is unresolved")
        if errors:
            candidate.state = CandidateState.UNRESOLVED
            candidate.verification_status = VerificationStatus.UNRESOLVED_REFERENCE
            candidate.validation_errors = errors
        else:
            candidate.state = CandidateState.VERIFIED
            candidate.verification_status = VerificationStatus.VERIFIED
            candidate.validation_errors = []
        return CandidateVerificationResult(
            candidate_id=candidate.id,
            state=candidate.state,
            verification_status=candidate.verification_status,
            errors=candidate.validation_errors,
        )


def _known_entity_refs(resolved_entities: list[ResolvedEntity]) -> set[str]:
    refs: set[str] = set()
    for entity in resolved_entities:
        refs.add(entity.canonical_id)
        refs.add(entity.canonical_name)
        refs.update(entity.candidate_ids)
        refs.update(entity.aliases)
    return refs
