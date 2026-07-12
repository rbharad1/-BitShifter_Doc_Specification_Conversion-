from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.output.generators import OutputGenerator
from app.pipeline.service import PipelineService


@dataclass
class DocumentEvaluationResult:
    path: str
    score: float
    metrics: dict[str, Any]


def _ratio(actual: int, minimum: int) -> float:
    if minimum <= 0:
        return 1.0
    if actual <= 0:
        return 0.0
    return min(float(actual) / float(minimum), 1.0)


def evaluate_document(path: Path, expected: dict[str, int]) -> DocumentEvaluationResult:
    payload = path.read_bytes()
    result = PipelineService().compile(path.name, payload)
    outputs = OutputGenerator().generate_all(result)
    json_payload = outputs.get("json", {})

    register_entries = len(json_payload.get("register_entries", []))
    signal_entries = len(json_payload.get("signal_entries", []))
    entities = len(json_payload.get("entities", []))
    relationships = len(json_payload.get("relationships", []))

    register_score = _ratio(register_entries, int(expected.get("min_register_entries", 0)))
    signal_score = _ratio(signal_entries, int(expected.get("min_signal_entries", 0)))
    entity_score = _ratio(entities, int(expected.get("min_entities", 0)))
    relationship_score = _ratio(relationships, int(expected.get("min_relationships", 0)))

    overall = round((register_score + signal_score + entity_score + relationship_score) / 4.0, 4)
    return DocumentEvaluationResult(
        path=str(path),
        score=overall,
        metrics={
            "register_entries": register_entries,
            "signal_entries": signal_entries,
            "entities": entities,
            "relationships": relationships,
            "register_score": register_score,
            "signal_score": signal_score,
            "entity_score": entity_score,
            "relationship_score": relationship_score,
        },
    )


def run_golden_set(golden_path: Path) -> dict[str, Any]:
    data = __import__("json").loads(golden_path.read_text(encoding="utf-8"))
    minimum_overall_score = float(data.get("minimum_overall_score", 0.5))

    results: list[DocumentEvaluationResult] = []
    for doc in data.get("documents", []):
        relative_path = Path(str(doc.get("path", "")))
        target_path = (golden_path.parent / relative_path).resolve()
        if not target_path.exists() or not target_path.is_file():
            continue
        expected = doc.get("expected", {}) if isinstance(doc.get("expected", {}), dict) else {}
        results.append(evaluate_document(target_path, expected))

    overall_score = round(sum(item.score for item in results) / len(results), 4) if results else 0.0
    status = "pass" if overall_score >= minimum_overall_score and results else "fail"

    return {
        "evaluation_version": str(data.get("evaluation_version", "1.0.0")),
        "status": status,
        "minimum_overall_score": minimum_overall_score,
        "overall_score": overall_score,
        "evaluated_documents": len(results),
        "documents": [
            {
                "path": item.path,
                "score": item.score,
                "metrics": item.metrics,
            }
            for item in results
        ],
    }
