from hardware_spec_compiler.candidate_store.models import CandidateEntity, CandidateState
from hardware_spec_compiler.candidate_store.repository import CandidateRepository
from hardware_spec_compiler.ir.models import SourceReference
from hardware_spec_compiler.ontology.entity_types import EntityType


def source_ref() -> SourceReference:
    return SourceReference(
        document_id="doc-1",
        section_path=["Architecture"],
        evidence_text="The DMA Controller is part of the memory subsystem.",
        source_hash="abc123",
    )


def test_candidate_repository_filters_by_state() -> None:
    repository = CandidateRepository()
    repository.add_entity(
        CandidateEntity(
            id="cand-1",
            entity_type=EntityType.MODULE,
            name="DMA Controller",
            source_refs=[source_ref()],
            evidence_quote="The DMA Controller is part of the memory subsystem.",
            confidence=0.8,
            producer="agent",
            state=CandidateState.VERIFICATION_REQUIRED,
        )
    )
    repository.add_entity(
        CandidateEntity(
            id="cand-2",
            entity_type=EntityType.CLOCK,
            name="core_clk",
            source_refs=[source_ref()],
            evidence_quote="The DMA Controller is part of the memory subsystem.",
            confidence=0.6,
            producer="deterministic",
            state=CandidateState.PROPOSED,
        )
    )

    assert len(repository.entities()) == 2
    proposed_ids = [candidate.id for candidate in repository.entities(CandidateState.PROPOSED)]
    assert proposed_ids == ["cand-2"]
