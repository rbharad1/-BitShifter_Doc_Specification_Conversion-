import json
from pathlib import Path

from app.evaluation import run_golden_set


def test_evaluation_protocol_reports_multicriteria_scorecards(tmp_path: Path) -> None:
    sample_path = tmp_path / "eval_sample.txt"
    sample_path.write_text(
        """
HSIE EVAL SAMPLE

1 Overview
DMA uses AXI and generates interrupt events.

2 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control register

3 Signal Table
Signal | Direction | Type | Reset | Description
irq | output | logic | 0 | Interrupt
""".strip(),
        encoding="utf-8",
    )

    golden_path = tmp_path / "golden_eval.json"
    golden_path.write_text(
        json.dumps(
            {
                "evaluation_version": "2.0.0",
                "protocol": {
                    "methodology": "hsie-v2-multicriteria",
                    "thresholds": {
                        "accuracy_min": 0.0,
                        "readability_min": 0.0,
                        "visualization_min": 0.0,
                        "robustness_min": 0.0,
                        "overall_min": 0.0,
                    },
                },
                "documents": [
                    {
                        "split": "dev",
                        "path": "eval_sample.txt",
                        "expected": {
                            "register_names": ["CTRL"],
                            "signal_names": ["irq"],
                            "entity_canonical_names": ["dma", "axi", "interrupt"],
                            "relationships": [
                                {"source": "dma", "target": "axi", "relation_type": "uses"}
                            ],
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    report = run_golden_set(golden_path)

    assert report["evaluation_protocol"]["methodology"] == "hsie-v2-multicriteria"
    assert report["evaluated_documents"] == 1
    assert report["scorecards"]

    scorecard = report["scorecards"][0]
    assert scorecard["split"] == "dev"
    assert "scores" in scorecard
    assert "accuracy" in scorecard["scores"]
    assert "readability" in scorecard["scores"]
    assert "visualization" in scorecard["scores"]
    assert "robustness" in scorecard["scores"]

    ground_truth_metrics = scorecard["metrics"]["ground_truth_metrics"]
    assert "extraction_f1" in ground_truth_metrics
    assert 0.0 <= float(ground_truth_metrics["extraction_f1"]) <= 1.0

    viz_metrics = scorecard["metrics"]["visualization_correctness"]
    assert "knowledge_graph" in viz_metrics
    assert "dependency" in viz_metrics
    assert "architecture" in viz_metrics
    assert "data_flow" in viz_metrics

    assert "split_summary" in report
    assert "dev" in report["split_summary"]
