import json
import time
from pathlib import Path

import requests


def main() -> int:
    out = "tmp_large_test.pdf"
    result = {}
    start = time.time()
    try:
        resp = requests.post(
            "http://127.0.0.1:8000/documents/outputs-path",
            json={"path": out, "hybrid": False},
            timeout=300,
        )
        result["elapsed_s"] = round(time.time() - start, 2)
        result["http"] = resp.status_code
        if resp.status_code == 200:
            data = resp.json()
            result["page_count"] = data.get("json", {}).get("source_metadata", {}).get("page_count")
            result["validation"] = data.get("validation_report", {}).get("status")
            result["warnings_count"] = len(data.get("json", {}).get("source_metadata", {}).get("warnings", []) or [])
        else:
            result["body"] = resp.text[:400]
    except Exception as exc:  # noqa: BLE001
        result["elapsed_s"] = round(time.time() - start, 2)
        result["error"] = repr(exc)

    Path("tmp_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
