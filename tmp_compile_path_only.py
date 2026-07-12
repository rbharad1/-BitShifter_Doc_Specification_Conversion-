import json
import time
from pathlib import Path

import requests


def timed(endpoint: str, body: dict) -> dict:
    start = time.time()
    try:
        resp = requests.post(f"http://127.0.0.1:8000{endpoint}", json=body, timeout=120)
        out = {"endpoint": endpoint, "http": resp.status_code, "elapsed_s": round(time.time() - start, 2)}
        if resp.status_code == 200:
            data = resp.json()
            meta = data.get("raw_document", {}).get("metadata", {})
            out["page_count"] = meta.get("page_count")
            out["warnings"] = len(data.get("raw_document", {}).get("warnings", []) or [])
        else:
            out["body"] = resp.text[:300]
        return out
    except Exception as exc:  # noqa: BLE001
        return {"endpoint": endpoint, "elapsed_s": round(time.time() - start, 2), "error": repr(exc)}


def main() -> int:
    results = [timed("/documents/compile-path", {"path": "tmp_large_test.pdf"})]
    Path("tmp_result.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
