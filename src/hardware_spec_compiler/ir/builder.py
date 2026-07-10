"""Build the canonical Hardware Specification IR from verified facts."""

from __future__ import annotations

from hardware_spec_compiler.ast.models import ASTNodeType, DocumentAST
from hardware_spec_compiler.candidate_store.models import (
    CandidateEntity,
    CandidateRelationship,
    CandidateState,
)
from hardware_spec_compiler.ingestion.models import NormalizedDocument, SourceLocation
from hardware_spec_compiler.ir.models import (
    DocumentMetadata,
    HardwareEntity,
    HardwareRelationship,
    HardwareSpecIR,
    ProcessingMetadata,
    SectionNode,
    SourceReference,
    VerificationStatus,
)
from hardware_spec_compiler.resolution.entity_resolver import ResolvedEntity


class HardwareIRBuilder:
    """Deterministically commit verified candidates into the canonical IR."""

    def build(
        self,
        document: NormalizedDocument,
        document_ast: DocumentAST,
        resolved_entities: list[ResolvedEntity],
        candidate_entities: list[CandidateEntity],
        candidate_relationships: list[CandidateRelationship],
        processing_metadata: ProcessingMetadata | None = None,
    ) -> HardwareSpecIR:
        """Build a canonical IR from verified candidate facts only."""

        entity_lookup = {candidate.id: candidate for candidate in candidate_entities}
        entities = [
            _hardware_entity(resolved, entity_lookup)
            for resolved in resolved_entities
            if _all_verified(resolved.candidate_ids, entity_lookup)
        ]
        entity_ref_to_id = _entity_ref_to_id(entities)
        relationships = [
            _hardware_relationship(candidate, entity_ref_to_id)
            for candidate in candidate_relationships
            if candidate.state == CandidateState.VERIFIED
            and candidate.verification_status == VerificationStatus.VERIFIED
            and candidate.source_entity_ref in entity_ref_to_id
            and candidate.target_entity_ref in entity_ref_to_id
        ]
        return HardwareSpecIR(
            document=_document_metadata(document),
            sections=_sections(document_ast),
            entities=entities,
            relationships=relationships,
            processing_metadata=processing_metadata or ProcessingMetadata(),
        )


def _document_metadata(document: NormalizedDocument) -> DocumentMetadata:
    return DocumentMetadata(
        id=document.document_id,
        title=document.title,
        source_format=document.source_format.value,
        source_hash=document.content_hash,
        page_count=len(document.pages),
    )


def _sections(document_ast: DocumentAST) -> list[SectionNode]:
    sections: list[SectionNode] = []
    for node in document_ast.nodes:
        if node.node_type != ASTNodeType.SECTION:
            continue
        sections.append(
            SectionNode(
                id=node.id,
                title=node.title or node.id,
                level=int(node.attributes.get("level") or 1),
                section_type="OTHER",
                parent_id=node.parent_id,
                child_ids=node.child_ids,
                source_refs=[
                    _source_ref(location, node.normalized_text)
                    for location in node.source_locations
                ],
            )
        )
    return sections


def _hardware_entity(
    resolved: ResolvedEntity, entity_lookup: dict[str, CandidateEntity]
) -> HardwareEntity:
    canonical = entity_lookup[resolved.canonical_id]
    source_refs = [
        source_ref
        for candidate_id in resolved.candidate_ids
        for source_ref in entity_lookup[candidate_id].source_refs
    ]
    return HardwareEntity(
        id=f"ent-{resolved.canonical_id}",
        type=canonical.entity_type,
        name=canonical.name,
        canonical_name=resolved.canonical_name,
        aliases=resolved.aliases,
        description=canonical.description,
        attributes=canonical.attributes,
        parent_id=canonical.parent_id,
        source_refs=source_refs,
        confidence=max(
            entity_lookup[candidate_id].confidence for candidate_id in resolved.candidate_ids
        ),
        verification_status=VerificationStatus.VERIFIED,
    )


def _hardware_relationship(
    candidate: CandidateRelationship, entity_ref_to_id: dict[str, str]
) -> HardwareRelationship:
    return HardwareRelationship(
        id=f"rel-{candidate.id}",
        source_id=entity_ref_to_id[candidate.source_entity_ref],
        relation_type=candidate.relationship_type,
        target_id=entity_ref_to_id[candidate.target_entity_ref],
        attributes=candidate.attributes,
        source_refs=candidate.source_refs,
        confidence=candidate.confidence,
        verification_status=VerificationStatus.VERIFIED,
    )


def _entity_ref_to_id(entities: list[HardwareEntity]) -> dict[str, str]:
    refs: dict[str, str] = {}
    for entity in entities:
        refs[entity.id] = entity.id
        refs[entity.name] = entity.id
        refs[entity.canonical_name] = entity.id
        for alias in entity.aliases:
            refs[alias] = entity.id
    return refs


def _all_verified(candidate_ids: list[str], entity_lookup: dict[str, CandidateEntity]) -> bool:
    return all(
        candidate_id in entity_lookup
        and entity_lookup[candidate_id].state == CandidateState.VERIFIED
        and entity_lookup[candidate_id].verification_status == VerificationStatus.VERIFIED
        for candidate_id in candidate_ids
    )


def _source_ref(location: SourceLocation, evidence_text: str) -> SourceReference:
    return SourceReference(
        document_id=location.document_id,
        page_number=location.page_number,
        section_path=location.section_path,
        paragraph_index=location.paragraph_index,
        line_start=location.line_start,
        line_end=location.line_end,
        table_id=location.table_id,
        row_index=location.row_index,
        column_name=location.column_name,
        bounding_box=location.bounding_box,
        evidence_text=evidence_text or "section heading",
        source_hash="unknown",
    )
