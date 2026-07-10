from hardware_spec_compiler.evaluation.evaluator import evaluate_ir
from hardware_spec_compiler.evaluation.models import (
    GoldAnnotation,
    GoldDiagramEdge,
    GoldEntity,
    GoldRelationship,
    GoldSection,
)
from hardware_spec_compiler.evaluation.reports import (
    compare_reports,
    read_evaluation_report,
    write_evaluation_reports,
)
from hardware_spec_compiler.ir.models import (
    DiagramEdge,
    DiagramSpecification,
    DiagramType,
    DocumentMetadata,
    HardwareEntity,
    HardwareRelationship,
    HardwareSpecIR,
    SectionNode,
    SourceReference,
    VerificationStatus,
)
from hardware_spec_compiler.ontology.entity_types import EntityType
from hardware_spec_compiler.ontology.relationship_types import RelationshipType


def test_evaluate_ir_scores_gold_annotations() -> None:
    ir = _ir()
    gold = _gold()

    report = evaluate_ir(ir, gold, run_id="eval-1")

    assert report.component_scores["entities"].f1 == 1.0
    assert report.component_scores["relationships"].f1 == 1.0
    assert report.component_scores["diagrams"].f1 == 1.0
    assert report.overall_f1 == 1.0


def test_evaluation_reports_and_regression_comparison(tmp_path) -> None:
    current = evaluate_ir(_ir(include_relationship=False), _gold(), run_id="current")
    baseline = evaluate_ir(_ir(), _gold(), run_id="baseline")

    write_evaluation_reports(current, tmp_path)
    loaded = read_evaluation_report(tmp_path / "evaluation_report.json")
    comparison = compare_reports(current, baseline)

    assert loaded.run_id == "current"
    assert (tmp_path / "evaluation_report.md").is_file()
    assert "relationships" in comparison.regressed_components


def _gold() -> GoldAnnotation:
    source_ref = _source_ref()
    return GoldAnnotation(
        document_id="doc-1",
        sections=[GoldSection(title="Overview", level=1, source_refs=[source_ref])],
        entities=[
            GoldEntity(name="DMA", type=EntityType.MODULE, source_refs=[source_ref]),
            GoldEntity(name="SRAM", type=EntityType.MEMORY, source_refs=[source_ref]),
        ],
        relationships=[
            GoldRelationship(
                source_name="DMA",
                relation_type=RelationshipType.TRANSFERS_TO,
                target_name="SRAM",
                source_refs=[source_ref],
            )
        ],
        diagram_edges=[
            GoldDiagramEdge(
                diagram_type=DiagramType.DATA_FLOW,
                source_name="DMA",
                relation_type=RelationshipType.TRANSFERS_TO,
                target_name="SRAM",
            )
        ],
    )


def _ir(include_relationship: bool = True) -> HardwareSpecIR:
    source_ref = _source_ref()
    dma = _entity("ent-dma", "DMA", EntityType.MODULE, source_ref)
    sram = _entity("ent-sram", "SRAM", EntityType.MEMORY, source_ref)
    relationships = (
        [
            HardwareRelationship(
                id="rel-flow",
                source_id=dma.id,
                relation_type=RelationshipType.TRANSFERS_TO,
                target_id=sram.id,
                source_refs=[source_ref],
                confidence=1.0,
                verification_status=VerificationStatus.VERIFIED,
            )
        ]
        if include_relationship
        else []
    )
    diagrams = (
        [
            DiagramSpecification(
                id="data_flow",
                diagram_type=DiagramType.DATA_FLOW,
                title="Data Flow",
                node_ids=[dma.id, sram.id],
                edges=[
                    DiagramEdge(
                        source_id=dma.id,
                        target_id=sram.id,
                        relation_type=RelationshipType.TRANSFERS_TO,
                    )
                ],
            )
        ]
        if include_relationship
        else []
    )
    return HardwareSpecIR(
        document=DocumentMetadata(
            id="doc-1",
            title="Demo",
            source_format="txt",
            source_hash="hash",
            page_count=0,
        ),
        sections=[SectionNode(id="section-1", title="Overview", level=1, section_type="OTHER")],
        entities=[dma, sram],
        relationships=relationships,
        diagrams=diagrams,
    )


def _entity(
    entity_id: str, name: str, entity_type: EntityType, source_ref: SourceReference
) -> HardwareEntity:
    return HardwareEntity(
        id=entity_id,
        type=entity_type,
        name=name,
        canonical_name=name,
        source_refs=[source_ref],
        confidence=1.0,
        verification_status=VerificationStatus.VERIFIED,
    )


def _source_ref() -> SourceReference:
    return SourceReference(
        document_id="doc-1",
        line_start=1,
        line_end=1,
        evidence_text="DMA transfers to SRAM.",
        source_hash="hash",
    )
