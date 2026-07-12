from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any
import json

from app.config import DEFAULT_CONFIG
from app.output.generators import OutputGenerator
from app.pipeline.service import PipelineService


@dataclass
class DocumentEvaluationResult:
    path: str
    split: str
    source_format: str
    score: float
    status: str
    scores: dict[str, float]
    metrics: dict[str, Any]


def _ratio(actual: int, minimum: int) -> float:
    if minimum <= 0:
        return 1.0
    if actual <= 0:
        return 0.0
    return min(float(actual) / float(minimum), 1.0)


def _safe_div(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return numerator / denominator


def _safe_id(raw: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in raw.lower())
    cleaned = cleaned.strip("_")
    return cleaned or "node"


def _as_entity_id(raw: str) -> str:
    value = raw.strip().lower()
    if value.startswith("ent_"):
        return _safe_id(value)
    return f"ent_{_safe_id(value)}"


def _set_metrics(actual: set[str], expected: set[str]) -> dict[str, float | int]:
    if not actual and not expected:
        return {
            "tp": 0,
            "fp": 0,
            "fn": 0,
            "precision": 1.0,
            "recall": 1.0,
            "f1": 1.0,
        }
    tp = len(actual & expected)
    fp = len(actual - expected)
    fn = len(expected - actual)
    precision = _safe_div(float(tp), float(tp + fp)) if (tp + fp) > 0 else 0.0
    recall = _safe_div(float(tp), float(tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = _safe_div(2.0 * precision * recall, precision + recall) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def _relationship_set_metrics(actual: set[tuple[str, str, str]], expected: set[tuple[str, str, str]]) -> dict[str, float | int]:
    if not actual and not expected:
        return {
            "tp": 0,
            "fp": 0,
            "fn": 0,
            "precision": 1.0,
            "recall": 1.0,
            "f1": 1.0,
        }
    tp = len(actual & expected)
    fp = len(actual - expected)
    fn = len(expected - actual)
    precision = _safe_div(float(tp), float(tp + fp)) if (tp + fp) > 0 else 0.0
    recall = _safe_div(float(tp), float(tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = _safe_div(2.0 * precision * recall, precision + recall) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def _extract_ground_truth_metrics(json_payload: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    expected_registers = {str(name).strip().upper() for name in expected.get("register_names", []) if str(name).strip()}
    expected_signals = {str(name).strip().upper() for name in expected.get("signal_names", []) if str(name).strip()}
    expected_entities = {str(name).strip().lower() for name in expected.get("entity_canonical_names", []) if str(name).strip()}

    expected_relationships: set[tuple[str, str, str]] = set()
    for item in expected.get("relationships", []):
        if not isinstance(item, dict):
            continue
        source = str(item.get("source", "")).strip()
        target = str(item.get("target", "")).strip()
        relation_type = str(item.get("relation_type", "")).strip().lower()
        if not source or not target or not relation_type:
            continue
        expected_relationships.add((_as_entity_id(source), _as_entity_id(target), relation_type))

    actual_registers = {
        str(item.get("name", "")).strip().upper()
        for item in json_payload.get("register_entries", [])
        if str(item.get("name", "")).strip()
    }
    actual_signals = {
        str(item.get("name", "")).strip().upper()
        for item in json_payload.get("signal_entries", [])
        if str(item.get("name", "")).strip()
    }
    actual_entities = {
        str(item.get("canonical_name", "")).strip().lower()
        for item in json_payload.get("entities", [])
        if str(item.get("canonical_name", "")).strip()
    }
    actual_relationships = {
        (
            _safe_id(str(item.get("source_entity_id", "")).strip()),
            _safe_id(str(item.get("target_entity_id", "")).strip()),
            str(item.get("relation_type", "")).strip().lower(),
        )
        for item in json_payload.get("relationships", [])
        if str(item.get("source_entity_id", "")).strip()
        and str(item.get("target_entity_id", "")).strip()
        and str(item.get("relation_type", "")).strip()
    }

    relationship_ground_truth = {
        (_safe_id(source), _safe_id(target), relation)
        for source, target, relation in expected_relationships
    }

    register_metrics = _set_metrics(actual_registers, expected_registers)
    signal_metrics = _set_metrics(actual_signals, expected_signals)
    entity_metrics = _set_metrics(actual_entities, expected_entities)
    relationship_metrics = _relationship_set_metrics(actual_relationships, relationship_ground_truth)

    groups: list[float] = []
    if expected_registers:
        groups.append(float(register_metrics["f1"]))
    if expected_signals:
        groups.append(float(signal_metrics["f1"]))
    if expected_entities:
        groups.append(float(entity_metrics["f1"]))
    if relationship_ground_truth:
        groups.append(float(relationship_metrics["f1"]))

    extraction_f1 = round(sum(groups) / len(groups), 4) if groups else 0.0
    macro_f1 = extraction_f1

    tp_total = int(register_metrics["tp"]) + int(signal_metrics["tp"]) + int(entity_metrics["tp"]) + int(relationship_metrics["tp"])
    fp_total = int(register_metrics["fp"]) + int(signal_metrics["fp"]) + int(entity_metrics["fp"]) + int(relationship_metrics["fp"])
    fn_total = int(register_metrics["fn"]) + int(signal_metrics["fn"]) + int(entity_metrics["fn"]) + int(relationship_metrics["fn"])
    micro_precision = _safe_div(float(tp_total), float(tp_total + fp_total)) if (tp_total + fp_total) > 0 else 0.0
    micro_recall = _safe_div(float(tp_total), float(tp_total + fn_total)) if (tp_total + fn_total) > 0 else 0.0
    micro_f1 = _safe_div(2.0 * micro_precision * micro_recall, micro_precision + micro_recall) if (micro_precision + micro_recall) > 0 else 0.0

    return {
        "has_ground_truth": bool(groups),
        "register": register_metrics,
        "signal": signal_metrics,
        "entity": entity_metrics,
        "relationship": relationship_metrics,
        "extraction_f1": extraction_f1,
        "macro_f1": round(macro_f1, 4),
        "micro": {
            "tp": tp_total,
            "fp": fp_total,
            "fn": fn_total,
            "precision": round(micro_precision, 4),
            "recall": round(micro_recall, 4),
            "f1": round(micro_f1, 4),
        },
    }


def _markdown_readability(markdown_payload: str) -> dict[str, Any]:
    lines = [line.rstrip() for line in markdown_payload.splitlines()]
    non_empty = [line for line in lines if line.strip()]
    headings = [line.strip() for line in lines if line.startswith("## ")]
    expected_sections = {
        "## Overview",
        "## Structure",
        "## Registers",
        "## Signals",
        "## Timing",
        "## Entities",
        "## Relationships",
    }
    section_coverage = _safe_div(float(len(set(headings) & expected_sections)), float(len(expected_sections)))

    order_targets = [section for section in [
        "## Overview",
        "## Structure",
        "## Registers",
        "## Signals",
        "## Timing",
        "## Entities",
        "## Relationships",
    ] if section in headings]
    order_score = 1.0
    if order_targets:
        indices = [headings.index(section) for section in order_targets]
        monotonic_pairs = sum(1 for index in range(1, len(indices)) if indices[index] >= indices[index - 1])
        order_score = _safe_div(float(monotonic_pairs), float(max(1, len(indices) - 1)))

    avg_line_length = _safe_div(float(sum(len(line) for line in non_empty)), float(len(non_empty))) if non_empty else 0.0
    avg_length_score = max(0.0, 1.0 - max(avg_line_length - 80.0, 0.0) / 80.0)

    long_lines = sum(1 for line in non_empty if len(line) > 140)
    long_line_score = max(0.0, 1.0 - _safe_div(float(long_lines), float(max(1, len(non_empty)))))

    bullet_lines = sum(1 for line in lines if line.strip().startswith("- ") or line.strip().startswith("* "))
    bullet_ratio = _safe_div(float(bullet_lines), float(max(1, len(lines))))
    if 0.05 <= bullet_ratio <= 0.60:
        bullet_score = 1.0
    else:
        bullet_score = max(0.0, 1.0 - min(abs(bullet_ratio - 0.25), 0.25) / 0.25)

    score = round(
        0.35 * section_coverage
        + 0.20 * order_score
        + 0.20 * avg_length_score
        + 0.15 * long_line_score
        + 0.10 * bullet_score,
        4,
    )

    return {
        "score": score,
        "section_coverage": round(section_coverage, 4),
        "order_score": round(order_score, 4),
        "avg_line_length": round(avg_line_length, 2),
        "avg_length_score": round(avg_length_score, 4),
        "long_line_score": round(long_line_score, 4),
        "bullet_ratio": round(bullet_ratio, 4),
        "bullet_score": round(bullet_score, 4),
    }


def _parse_mermaid_nodes(diagram: str) -> set[str]:
    node_ids: set[str] = set()
    for line in diagram.splitlines():
        match = re.match(r"^\s*([A-Za-z0-9_]+)\s*\[", line)
        if match:
            node_ids.add(match.group(1))
    return node_ids


def _parse_mermaid_edges(diagram: str) -> set[tuple[str, str]]:
    edges: set[tuple[str, str]] = set()
    for line in diagram.splitlines():
        match = re.match(
            r"^\s*([A-Za-z0-9_]+)(?:\[[^\]]*\])?\s*-->\s*([A-Za-z0-9_]+)(?:\[[^\]]*\])?\s*$",
            line,
        )
        if match:
            edges.add((match.group(1), match.group(2)))
    return edges


def _parse_mermaid_labeled_edges(diagram: str) -> set[tuple[str, str, str]]:
    edges: set[tuple[str, str, str]] = set()
    for line in diagram.splitlines():
        match = re.match(
            r"^\s*([A-Za-z0-9_]+)(?:\[[^\]]*\])?\s*--\s*(.*?)\s*-->\s*([A-Za-z0-9_]+)(?:\[[^\]]*\])?\s*$",
            line,
        )
        if match:
            edges.add((match.group(1), match.group(3), match.group(2).strip().lower()))
    return edges


def _diagram_semantic_metrics(outputs: dict[str, Any]) -> dict[str, Any]:
    json_payload = outputs.get("json", {})
    mermaid_payload = outputs.get("mermaid", {})

    # Knowledge graph semantic validation against extracted entities/relationships.
    kg_diagram = str(mermaid_payload.get("knowledge_graph", ""))
    kg_nodes_actual = _parse_mermaid_nodes(kg_diagram)
    kg_edges_actual = _parse_mermaid_labeled_edges(kg_diagram)
    kg_nodes_expected = {
        _safe_id(str(entity.get("id", "")))
        for entity in json_payload.get("entities", [])
        if str(entity.get("id", "")).strip()
    }
    kg_edges_expected = {
        (
            _safe_id(str(relationship.get("source_entity_id", ""))),
            _safe_id(str(relationship.get("target_entity_id", ""))),
            str(relationship.get("relation_type", "")).strip().lower(),
        )
        for relationship in json_payload.get("relationships", [])
        if str(relationship.get("source_entity_id", "")).strip()
        and str(relationship.get("target_entity_id", "")).strip()
        and str(relationship.get("relation_type", "")).strip()
    }
    kg_node_metrics = _set_metrics(kg_nodes_actual, kg_nodes_expected)
    kg_edge_metrics = _relationship_set_metrics(kg_edges_actual, kg_edges_expected)
    kg_score = round(
        0.4 * float(kg_node_metrics["recall"]) + 0.6 * float(kg_edge_metrics["f1"]) if kg_edges_expected else float(kg_node_metrics["recall"]),
        4,
    )

    # Dependency graph validation against register/signal entities.
    dependency_diagram = str(mermaid_payload.get("dependency", ""))
    dep_nodes_actual = {
        node_id
        for node_id in _parse_mermaid_nodes(dependency_diagram)
        if node_id.startswith("reg_") or node_id.startswith("sig_")
    }
    dep_edges_actual = {edge for edge in _parse_mermaid_edges(dependency_diagram) if edge[0] == "doc"}
    dep_nodes_expected = {
        _safe_id(f"reg_{str(item.get('name', '')).strip()}")
        for item in json_payload.get("register_entries", [])
        if str(item.get("name", "")).strip()
    } | {
        _safe_id(f"sig_{str(item.get('name', '')).strip()}")
        for item in json_payload.get("signal_entries", [])
        if str(item.get("name", "")).strip()
    }
    dep_edges_expected = {("doc", node_id) for node_id in dep_nodes_expected}
    dep_node_metrics = _set_metrics(dep_nodes_actual, dep_nodes_expected)
    dep_edge_metrics = _relationship_set_metrics(
        {(source, target, "contains") for source, target in dep_edges_actual},
        {(source, target, "contains") for source, target in dep_edges_expected},
    )
    dependency_score = round(0.5 * float(dep_node_metrics["f1"]) + 0.5 * float(dep_edge_metrics["recall"]), 4)

    # Architecture diagram validation against structure nodes.
    architecture_diagram = str(mermaid_payload.get("architecture", ""))
    architecture_nodes_actual = {
        node_id
        for node_id in _parse_mermaid_nodes(architecture_diagram)
        if node_id not in {"root", "empty"}
    }
    architecture_nodes_expected = {
        _safe_id(str(node.get("id", "")))
        for node in json_payload.get("structure", [])
        if int(node.get("level", 0)) > 0 and str(node.get("id", "")).strip()
    }
    architecture_node_metrics = _set_metrics(architecture_nodes_actual, architecture_nodes_expected)
    architecture_score = round(float(architecture_node_metrics["recall"]), 4)

    # Data-flow diagram baseline correctness against expected canonical edges.
    data_flow_diagram = str(mermaid_payload.get("data_flow", ""))
    data_flow_edges_actual = _parse_mermaid_edges(data_flow_diagram)
    data_flow_edges_expected = {
        ("source", "parser"),
        ("parser", "structure"),
        ("structure", "objects"),
        ("objects", "hir"),
        ("hir", "markdown"),
        ("hir", "json"),
        ("hir", "mermaid"),
    }
    data_flow_metrics = _relationship_set_metrics(
        {(source, target, "flow") for source, target in data_flow_edges_actual},
        {(source, target, "flow") for source, target in data_flow_edges_expected},
    )
    data_flow_score = round(float(data_flow_metrics["f1"]), 4)

    overall_score = round((kg_score + dependency_score + architecture_score + data_flow_score) / 4.0, 4)
    return {
        "score": overall_score,
        "knowledge_graph": {
            "score": kg_score,
            "node_metrics": kg_node_metrics,
            "edge_metrics": kg_edge_metrics,
        },
        "dependency": {
            "score": dependency_score,
            "node_metrics": dep_node_metrics,
            "edge_metrics": dep_edge_metrics,
        },
        "architecture": {
            "score": architecture_score,
            "node_metrics": architecture_node_metrics,
        },
        "data_flow": {
            "score": data_flow_score,
            "edge_metrics": data_flow_metrics,
        },
    }


def _robustness_metrics(outputs: dict[str, Any], result_payload: dict[str, Any]) -> dict[str, Any]:
    validation_report = outputs.get("validation_report", {})
    validation_pass = 1.0 if str(validation_report.get("status", "")).lower() == "pass" else 0.0

    markdown_payload = str(outputs.get("markdown", ""))
    mermaid_payload = outputs.get("mermaid", {})
    json_payload = outputs.get("json", {})

    mermaid_fields = ["architecture", "dependency", "data_flow", "knowledge_graph"]
    mermaid_non_empty = sum(1 for field in mermaid_fields if str(mermaid_payload.get(field, "")).strip())
    mermaid_score = _safe_div(float(mermaid_non_empty), float(len(mermaid_fields)))

    markdown_score = 1.0 if markdown_payload.strip() else 0.0
    json_contract_score = 1.0 if str(json_payload.get("output_schema_version", "")).strip() else 0.0

    warnings = result_payload.get("raw_document", {}).get("warnings", [])
    warning_penalty_score = max(0.0, 1.0 - 0.1 * float(len(warnings)))

    score = round((validation_pass + mermaid_score + markdown_score + json_contract_score + warning_penalty_score) / 5.0, 4)
    return {
        "score": score,
        "validation_pass": bool(validation_pass),
        "mermaid_non_empty_ratio": round(mermaid_score, 4),
        "markdown_non_empty": bool(markdown_score),
        "json_contract_present": bool(json_contract_score),
        "warning_count": len(warnings),
        "warning_penalty_score": round(warning_penalty_score, 4),
    }


def _thresholds_from(data: dict[str, Any]) -> dict[str, float]:
    protocol = data.get("protocol", {}) if isinstance(data.get("protocol", {}), dict) else {}
    configured = protocol.get("thresholds", {}) if isinstance(protocol.get("thresholds", {}), dict) else {}
    return {
        "accuracy_min": float(configured.get("accuracy_min", 0.55)),
        "readability_min": float(configured.get("readability_min", 0.60)),
        "visualization_min": float(configured.get("visualization_min", 0.60)),
        "robustness_min": float(configured.get("robustness_min", 0.60)),
        "overall_min": float(configured.get("overall_min", float(data.get("minimum_overall_score", 0.55)))),
    }


def _documents_from(data: dict[str, Any]) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for item in data.get("documents", []):
        if isinstance(item, dict):
            documents.append(item)

    for item in data.get("dev_documents", []):
        if isinstance(item, dict):
            clone = dict(item)
            clone.setdefault("split", "dev")
            documents.append(clone)

    for item in data.get("unseen_documents", []):
        if isinstance(item, dict):
            clone = dict(item)
            clone.setdefault("split", "unseen")
            documents.append(clone)

    return documents


def _validate_dataset_coverage(
    documents: list[DocumentEvaluationResult],
    required_min_docs_per_split: int,
    required_min_formats_per_split: int,
    require_split_balance: bool,
) -> dict[str, Any]:
    split_map: dict[str, list[DocumentEvaluationResult]] = {
        "dev": [doc for doc in documents if doc.split == "dev"],
        "unseen": [doc for doc in documents if doc.split == "unseen"],
    }
    issues: list[str] = []
    coverage_by_split: dict[str, Any] = {}

    for split_name, group in split_map.items():
        formats = sorted({doc.source_format for doc in group})
        coverage_by_split[split_name] = {
            "document_count": len(group),
            "formats": formats,
            "format_count": len(formats),
        }
        if len(group) < required_min_docs_per_split:
            issues.append(
                f"split={split_name}: requires at least {required_min_docs_per_split} docs, found {len(group)}"
            )
        if len(formats) < required_min_formats_per_split:
            issues.append(
                f"split={split_name}: requires at least {required_min_formats_per_split} formats, found {len(formats)}"
            )

    if require_split_balance:
        if not split_map["dev"]:
            issues.append("missing dev split documents")
        if not split_map["unseen"]:
            issues.append("missing unseen split documents")

    return {
        "status": "pass" if not issues else "fail",
        "issues": issues,
        "required": {
            "min_docs_per_split": required_min_docs_per_split,
            "min_formats_per_split": required_min_formats_per_split,
            "require_split_balance": require_split_balance,
        },
        "coverage_by_split": coverage_by_split,
    }


def _aggregate_documents(documents: list[DocumentEvaluationResult], thresholds: dict[str, float]) -> dict[str, Any]:
    if not documents:
        return {
            "document_count": 0,
            "pass_count": 0,
            "status": "not_applicable",
            "average_scores": {
                "accuracy": 0.0,
                "readability": 0.0,
                "visualization": 0.0,
                "robustness": 0.0,
                "overall": 0.0,
            },
        }

    average_accuracy = round(sum(item.scores["accuracy"] for item in documents) / len(documents), 4)
    average_readability = round(sum(item.scores["readability"] for item in documents) / len(documents), 4)
    average_visualization = round(sum(item.scores["visualization"] for item in documents) / len(documents), 4)
    average_robustness = round(sum(item.scores["robustness"] for item in documents) / len(documents), 4)
    average_overall = round(sum(item.score for item in documents) / len(documents), 4)
    pass_count = sum(1 for item in documents if item.status == "pass")

    status = "pass" if (
        average_accuracy >= thresholds["accuracy_min"]
        and average_readability >= thresholds["readability_min"]
        and average_visualization >= thresholds["visualization_min"]
        and average_robustness >= thresholds["robustness_min"]
        and average_overall >= thresholds["overall_min"]
    ) else "fail"

    return {
        "document_count": len(documents),
        "pass_count": pass_count,
        "status": status,
        "average_scores": {
            "accuracy": average_accuracy,
            "readability": average_readability,
            "visualization": average_visualization,
            "robustness": average_robustness,
            "overall": average_overall,
        },
    }


def evaluate_document(
    path: Path,
    expected: dict[str, Any],
    split: str,
    thresholds: dict[str, float],
) -> DocumentEvaluationResult:
    payload = path.read_bytes()
    result = PipelineService().compile(path.name, payload)
    result_payload = result.model_dump()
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

    count_based_accuracy = round((register_score + signal_score + entity_score + relationship_score) / 4.0, 4)
    ground_truth_metrics = _extract_ground_truth_metrics(json_payload, expected)

    if bool(ground_truth_metrics.get("has_ground_truth", False)):
        accuracy_score = float(ground_truth_metrics.get("extraction_f1", 0.0))
    else:
        accuracy_score = count_based_accuracy

    readability_metrics = _markdown_readability(str(outputs.get("markdown", "")))
    visualization_metrics = _diagram_semantic_metrics(outputs)
    robustness_metrics = _robustness_metrics(outputs, result_payload)

    overall = round(
        (
            accuracy_score
            + float(readability_metrics.get("score", 0.0))
            + float(visualization_metrics.get("score", 0.0))
            + float(robustness_metrics.get("score", 0.0))
        )
        / 4.0,
        4,
    )

    status = "pass" if (
        accuracy_score >= thresholds["accuracy_min"]
        and float(readability_metrics.get("score", 0.0)) >= thresholds["readability_min"]
        and float(visualization_metrics.get("score", 0.0)) >= thresholds["visualization_min"]
        and float(robustness_metrics.get("score", 0.0)) >= thresholds["robustness_min"]
        and overall >= thresholds["overall_min"]
    ) else "fail"

    return DocumentEvaluationResult(
        path=str(path),
        split=split,
        source_format=str(result.hir.document_metadata.source_format.value),
        score=overall,
        status=status,
        scores={
            "accuracy": round(accuracy_score, 4),
            "readability": float(readability_metrics.get("score", 0.0)),
            "visualization": float(visualization_metrics.get("score", 0.0)),
            "robustness": float(robustness_metrics.get("score", 0.0)),
            "overall": overall,
        },
        metrics={
            "register_entries": register_entries,
            "signal_entries": signal_entries,
            "entities": entities,
            "relationships": relationships,
            "register_score": register_score,
            "signal_score": signal_score,
            "entity_score": entity_score,
            "relationship_score": relationship_score,
            "count_based_accuracy": count_based_accuracy,
            "ground_truth_metrics": ground_truth_metrics,
            "markdown_readability": readability_metrics,
            "visualization_correctness": visualization_metrics,
            "robustness": robustness_metrics,
        },
    )


def run_golden_set(golden_path: Path) -> dict[str, Any]:
    data = json.loads(golden_path.read_text(encoding="utf-8"))
    thresholds = _thresholds_from(data)
    minimum_overall_score = float(data.get("minimum_overall_score", thresholds["overall_min"]))

    results: list[DocumentEvaluationResult] = []
    for doc in _documents_from(data):
        relative_path = Path(str(doc.get("path", "")))
        target_path = (golden_path.parent / relative_path).resolve()
        if not target_path.exists() or not target_path.is_file():
            continue
        expected = doc.get("expected", {}) if isinstance(doc.get("expected", {}), dict) else {}
        split = str(doc.get("split", "unassigned")).strip().lower() or "unassigned"
        results.append(evaluate_document(target_path, expected, split=split, thresholds=thresholds))

    overall_score = round(sum(item.score for item in results) / len(results), 4) if results else 0.0

    dataset_coverage = _validate_dataset_coverage(
        results,
        required_min_docs_per_split=max(1, int(data.get("min_docs_per_split", DEFAULT_CONFIG.evaluation_min_docs_per_split))),
        required_min_formats_per_split=max(1, int(data.get("min_formats_per_split", DEFAULT_CONFIG.evaluation_min_formats_per_split))),
        require_split_balance=bool(data.get("require_split_balance", DEFAULT_CONFIG.evaluation_require_split_balance)),
    )

    split_groups = {
        "dev": [item for item in results if item.split == "dev"],
        "unseen": [item for item in results if item.split == "unseen"],
        "unassigned": [item for item in results if item.split not in {"dev", "unseen"}],
    }

    split_report = {
        key: _aggregate_documents(group, thresholds)
        for key, group in split_groups.items()
    }

    global_aggregate = _aggregate_documents(results, thresholds)
    status = "pass" if (
        bool(results)
        and overall_score >= max(minimum_overall_score, thresholds["overall_min"])
        and global_aggregate.get("status") == "pass"
        and dataset_coverage.get("status") == "pass"
    ) else "fail"

    scorecards = [
        {
            "path": item.path,
            "split": item.split,
            "source_format": item.source_format,
            "status": item.status,
            "scores": item.scores,
            "metrics": item.metrics,
        }
        for item in results
    ]

    return {
        "evaluation_version": str(data.get("evaluation_version", "1.0.0")),
        "evaluation_protocol": {
            "methodology": str(
                (
                    data.get("protocol", {})
                    if isinstance(data.get("protocol", {}), dict)
                    else {}
                ).get("methodology", "hsie-v2-multicriteria")
            ),
            "thresholds": thresholds,
        },
        "status": status,
        "minimum_overall_score": minimum_overall_score,
        "overall_score": overall_score,
        "dataset_coverage": dataset_coverage,
        "overall_summary": global_aggregate,
        "split_summary": split_report,
        "evaluated_documents": len(results),
        "scorecards": scorecards,
        "documents": [
            {
                "path": item.path,
                "score": item.score,
                "split": item.split,
            "source_format": item.source_format,
                "status": item.status,
                "scores": item.scores,
                "metrics": item.metrics,
            }
            for item in results
        ],
    }
