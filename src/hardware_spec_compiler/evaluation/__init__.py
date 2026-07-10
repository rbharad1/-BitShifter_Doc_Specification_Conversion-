"""Evaluation exports."""

from hardware_spec_compiler.evaluation.evaluator import evaluate_ir
from hardware_spec_compiler.evaluation.models import (
    EvaluationReport,
    GoldAnnotation,
    MetricScore,
    RegressionComparison,
)
from hardware_spec_compiler.evaluation.reports import (
    compare_reports,
    read_evaluation_report,
    write_evaluation_reports,
    write_regression_comparison,
)

__all__ = [
    "EvaluationReport",
    "GoldAnnotation",
    "MetricScore",
    "RegressionComparison",
    "compare_reports",
    "evaluate_ir",
    "read_evaluation_report",
    "write_regression_comparison",
    "write_evaluation_reports",
]
