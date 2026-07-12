import json
from pathlib import Path

from app.evaluation import run_golden_set


def test_evaluation_fails_when_split_coverage_is_missing(tmp_path: Path) -> None:
    sample_path = tmp_path / "single.txt"
    sample_path.write_text(
        """
SINGLE SAMPLE

1 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control
""".strip(),
        encoding="utf-8",
    )

    golden_path = tmp_path / "golden.json"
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
                "require_split_balance": True,
                "min_docs_per_split": 1,
                "min_formats_per_split": 1,
                "documents": [
                    {"split": "dev", "path": "single.txt", "expected": {"min_register_entries": 1}}
                ],
            }
        ),
        encoding="utf-8",
    )

    report = run_golden_set(golden_path)
    assert report["dataset_coverage"]["status"] == "fail"
    assert report["status"] == "fail"
    assert report["dataset_coverage"]["issues"]
