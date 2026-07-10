"""Deterministic evaluation of Hardware Specification IR against gold annotations."""

from __future__ import annotations

from collections.abc import Iterable

from hardware_spec_compiler.evaluation.models import (
    EvaluationReport,
    GoldAnnotation,
    MetricScore,
)
from hardware_spec_compiler.ir.models import HardwareSpecIR, SourceReference


def evaluate_ir(
    ir: HardwareSpecIR, gold: GoldAnnotation, run_id: str = "manual"
) -> EvaluationReport:
    """Evaluate an IR against one gold annotation file."""

    scores = {
        "structure": _score(
            "structure",
            {
                _section_key(section.title, section.level, section.parent_title)
                for section in gold.sections
            },
            {_section_key(section.title, section.level, None) for section in ir.sections},
        ),
        "entities": _score(
            "entities",
            {_entity_key(entity.name, entity.type.value) for entity in gold.entities},
            {_entity_key(entity.name, entity.type.value) for entity in ir.entities},
        ),
        "relationships": _score(
            "relationships",
            {
                _relationship_key(
                    relationship.source_name,
                    relationship.relation_type.value,
                    relationship.target_name,
                )
                for relationship in gold.relationships
            },
            {
                _relationship_key(
                    _entity_name(ir, relationship.source_id),
                    relationship.relation_type.value,
                    _entity_name(ir, relationship.target_id),
                )
                for relationship in ir.relationships
            },
        ),
        "requirements": _score(
            "requirements",
            {
                _requirement_key(
                    requirement.requirement_identifier,
                    requirement.text,
                    requirement.normative_strength.value,
                )
                for requirement in gold.requirements
            },
            {
                _requirement_key(
                    requirement.requirement_identifier,
                    requirement.text,
                    requirement.normative_strength.value,
                )
                for requirement in ir.requirements
            },
        ),
        "provenance": _score(
            "provenance",
            _gold_provenance_keys(gold),
            _ir_provenance_keys(ir),
        ),
        "diagrams": _score(
            "diagrams",
            {
                _diagram_key(
                    edge.diagram_type.value,
                    edge.source_name,
                    edge.relation_type.value,
                    edge.target_name,
                )
                for edge in gold.diagram_edges
            },
            {
                _diagram_key(
                    diagram.diagram_type.value,
                    _entity_name(ir, edge.source_id),
                    edge.relation_type.value,
                    _entity_name(ir, edge.target_id),
                )
                for diagram in ir.diagrams
                for edge in diagram.edges
            },
        ),
    }
    return EvaluationReport(
        run_id=run_id,
        document_id=gold.document_id,
        component_scores=scores,
        overall_f1=_average(score.f1 for score in scores.values()),
        notes=_notes(ir, gold),
    )


def _score(component: str, expected: set[str], actual: set[str]) -> MetricScore:
    true_positives = expected & actual
    false_positives = actual - expected
    false_negatives = expected - actual
    precision = len(true_positives) / len(actual) if actual else (1.0 if not expected else 0.0)
    recall = len(true_positives) / len(expected) if expected else 1.0
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return MetricScore(
        component=component,
        expected_count=len(expected),
        actual_count=len(actual),
        true_positive_count=len(true_positives),
        false_positives=sorted(false_positives),
        false_negatives=sorted(false_negatives),
        precision=round(precision, 6),
        recall=round(recall, 6),
        f1=round(f1, 6),
    )


def _entity_name(ir: HardwareSpecIR, entity_id: str) -> str:
    for entity in ir.entities:
        if entity.id == entity_id:
            return entity.name
    return entity_id


def _gold_provenance_keys(gold: GoldAnnotation) -> set[str]:
    refs = [
        *(source_ref for section in gold.sections for source_ref in section.source_refs),
        *(source_ref for entity in gold.entities for source_ref in entity.source_refs),
        *(
            source_ref
            for relationship in gold.relationships
            for source_ref in relationship.source_refs
        ),
        *(
            source_ref
            for requirement in gold.requirements
            for source_ref in requirement.source_refs
        ),
    ]
    return {_source_ref_key(source_ref) for source_ref in refs}


def _ir_provenance_keys(ir: HardwareSpecIR) -> set[str]:
    refs = [
        *(source_ref for section in ir.sections for source_ref in section.source_refs),
        *(source_ref for entity in ir.entities for source_ref in entity.source_refs),
        *(
            source_ref
            for relationship in ir.relationships
            for source_ref in relationship.source_refs
        ),
        *(source_ref for requirement in ir.requirements for source_ref in requirement.source_refs),
    ]
    return {_source_ref_key(source_ref) for source_ref in refs}


def _source_ref_key(source_ref: SourceReference) -> str:
    return "|".join(
        [
            _normalize(source_ref.document_id),
            str(source_ref.page_number or ""),
            str(source_ref.paragraph_index or ""),
            str(source_ref.line_start or ""),
            str(source_ref.line_end or ""),
            _normalize(source_ref.table_id or ""),
            str(source_ref.row_index or ""),
            _normalize(source_ref.column_name or ""),
            _normalize(source_ref.evidence_text),
        ]
    )


def _section_key(title: str, level: int, parent_title: str | None) -> str:
    return f"{level}|{_normalize(parent_title or '')}|{_normalize(title)}"


def _entity_key(name: str, entity_type: str) -> str:
    return f"{_normalize(entity_type)}|{_normalize(name)}"


def _relationship_key(source_name: str, relation_type: str, target_name: str) -> str:
    return f"{_normalize(source_name)}|{_normalize(relation_type)}|{_normalize(target_name)}"


def _requirement_key(identifier: str | None, text: str, strength: str) -> str:
    return f"{_normalize(identifier or '')}|{_normalize(strength)}|{_normalize(text)}"


def _diagram_key(diagram_type: str, source_name: str, relation_type: str, target_name: str) -> str:
    return "|".join(
        [
            _normalize(diagram_type),
            _normalize(source_name),
            _normalize(relation_type),
            _normalize(target_name),
        ]
    )


def _normalize(value: str) -> str:
    return " ".join(value.casefold().strip().split())


def _average(values: Iterable[float]) -> float:
    numbers = list(values)
    return round(sum(numbers) / len(numbers), 6) if numbers else 1.0


def _notes(ir: HardwareSpecIR, gold: GoldAnnotation) -> list[str]:
    notes: list[str] = []
    if ir.document.id != gold.document_id:
        notes.append(f"IR document ID {ir.document.id} differs from gold {gold.document_id}.")
    if ir.validation_issues:
        notes.append(f"IR contains {len(ir.validation_issues)} validation issue(s).")
    return notes
