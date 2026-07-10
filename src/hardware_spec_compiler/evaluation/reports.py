"""Evaluation report serialization and regression comparison."""

from __future__ import annotations

import json
from pathlib import Path

from hardware_spec_compiler.evaluation.models import (
    EvaluationReport,
    RegressionComparison,
    RegressionDelta,
)


def write_evaluation_reports(report: EvaluationReport, output_dir: Path) -> None:
    """Write JSON and Markdown evaluation reports."""

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "evaluation_report.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    (output_dir / "evaluation_report.md").write_text(_markdown_report(report), encoding="utf-8")


def read_evaluation_report(path: Path) -> EvaluationReport:
    """Read and validate an evaluation report JSON file."""

    return EvaluationReport.model_validate_json(path.read_text(encoding="utf-8"))


def compare_reports(
    current: EvaluationReport, baseline: EvaluationReport, tolerance: float = 0.0
) -> RegressionComparison:
    """Compare current metrics to a baseline report."""

    components = sorted(set(current.component_scores) | set(baseline.component_scores))
    deltas: list[RegressionDelta] = []
    regressed: list[str] = []
    for component in components:
        current_score = current.component_scores.get(component)
        baseline_score = baseline.component_scores.get(component)
        current_f1 = current_score.f1 if current_score is not None else 0.0
        baseline_f1 = baseline_score.f1 if baseline_score is not None else 0.0
        delta = round(current_f1 - baseline_f1, 6)
        status = _regression_status(delta, tolerance)
        if status == "regressed":
            regressed.append(component)
        deltas.append(
            RegressionDelta(
                component=component,
                baseline_f1=baseline_f1,
                current_f1=current_f1,
                delta_f1=delta,
                status=status,
            )
        )
    return RegressionComparison(
        baseline_run_id=baseline.run_id,
        current_run_id=current.run_id,
        deltas=deltas,
        regressed_components=regressed,
    )


def _regression_status(delta: float, tolerance: float) -> str:
    if delta < -tolerance:
        return "regressed"
    if delta > tolerance:
        return "improved"
    return "unchanged"


def write_regression_comparison(comparison: RegressionComparison, output_dir: Path) -> None:
    """Write a JSON regression comparison report."""

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "regression_comparison.json").write_text(
        json.dumps(comparison.model_dump(mode="json"), indent=2), encoding="utf-8"
    )


def _markdown_report(report: EvaluationReport) -> str:
    lines = [
        f"# Evaluation Report {report.run_id}",
        "",
        f"- Document: `{report.document_id}`",
        f"- Overall F1: `{report.overall_f1:.3f}`",
        "",
        "## Component Metrics",
        "",
        "| Component | Precision | Recall | F1 | TP | Expected | Actual |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for score in report.component_scores.values():
        lines.append(
            "| "
            f"{score.component} | {score.precision:.3f} | {score.recall:.3f} | "
            f"{score.f1:.3f} | {score.true_positive_count} | "
            f"{score.expected_count} | {score.actual_count} |"
        )
    if report.notes:
        lines.extend(["", "## Notes", ""])
        lines.extend(f"- {note}" for note in report.notes)
    return "\n".join(lines) + "\n"
