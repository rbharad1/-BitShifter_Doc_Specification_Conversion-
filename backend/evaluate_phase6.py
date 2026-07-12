from __future__ import annotations

import json
from pathlib import Path
import sys

from app.evaluation import run_golden_set


def main() -> int:
    golden_path = Path(__file__).resolve().parent / "evaluation" / "golden_set.json"
    report = run_golden_set(golden_path)
    print(json.dumps(report, indent=2))
    return 0 if report.get("status") == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
