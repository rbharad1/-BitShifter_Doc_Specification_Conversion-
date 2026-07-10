from hardware_spec_compiler.candidate_store.models import CandidateEntity
from hardware_spec_compiler.ir.models import SourceReference
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.resolution.entity_resolver import EntityResolver


def test_entity_resolver_merges_acronym_aliases_for_same_type() -> None:
    source_ref = SourceReference(
        document_id="doc-1",
        evidence_text="Direct Memory Access Controller (DMA) moves data.",
        source_hash="hash",
    )
    candidates = [
        CandidateEntity(
            id="cand-1",
            entity_type=EntityType.MODULE,
            name="Direct Memory Access Controller",
            aliases=["DMA"],
            source_refs=[source_ref],
            evidence_quote="Direct Memory Access Controller (DMA) moves data.",
            confidence=0.8,
            producer="agent",
        ),
        CandidateEntity(
            id="cand-2",
            entity_type=EntityType.MODULE,
            name="DMA",
            source_refs=[source_ref],
            evidence_quote="Direct Memory Access Controller (DMA) moves data.",
            confidence=0.7,
            producer="deterministic",
        ),
    ]

    resolved = EntityResolver().resolve(candidates)

    assert len(resolved) == 1
    assert resolved[0].candidate_ids == ["cand-1", "cand-2"]
    assert "DMA" in resolved[0].aliases


def test_entity_resolver_does_not_merge_different_types() -> None:
    source_ref = SourceReference(document_id="doc-1", evidence_text="DMA", source_hash="hash")
    resolved = EntityResolver().resolve(
        [
            CandidateEntity(
                id="cand-1",
                entity_type=EntityType.MODULE,
                name="DMA",
                source_refs=[source_ref],
                evidence_quote="DMA",
                confidence=0.8,
                producer="agent",
            ),
            CandidateEntity(
                id="cand-2",
                entity_type=EntityType.INTERFACE,
                name="DMA",
                source_refs=[source_ref],
                evidence_quote="DMA",
                confidence=0.8,
                producer="agent",
            ),
        ]
    )

    assert len(resolved) == 2
