import time
from pathlib import Path

import fitz  # PyMuPDF


def build_large_pdf(src: str, out: str, target_pages: int) -> int:
    doc = fitz.open(src)
    big = fitz.open()
    while big.page_count < target_pages:
        big.insert_pdf(doc)
    # Trim to target
    if big.page_count > target_pages:
        big.delete_pages(range(target_pages, big.page_count))
    big.save(out)
    pages = big.page_count
    big.close()
    doc.close()
    return pages


def main() -> int:
    src = "Parsing Document/ds3231.pdf"
    out = "tmp_large_test.pdf"
    pages = build_large_pdf(src, out, 200)
    size_mb = round(Path(out).stat().st_size / (1024 * 1024), 2)
    print(f"Built {out}: pages={pages} size={size_mb}MB")

    # Time deterministic compile via backend (hybrid off for pure parse timing).
    import requests

    start = time.time()
    try:
        resp = requests.post(
            "http://127.0.0.1:8000/documents/outputs-path",
            json={"path": out, "hybrid": False},
            timeout=300,
        )
        elapsed = round(time.time() - start, 2)
        print(f"HTTP {resp.status_code} ELAPSED {elapsed}s")
        if resp.status_code != 200:
            print("BODY", resp.text[:500])
        else:
            data = resp.json()
            print("page_count", data.get("json", {}).get("source_metadata", {}).get("page_count"))
            print("validation", data.get("validation_report", {}).get("status"))
    except Exception as exc:  # noqa: BLE001
        print("ERROR", repr(exc), "ELAPSED", round(time.time() - start, 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
