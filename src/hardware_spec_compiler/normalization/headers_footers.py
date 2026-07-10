"""Repeated header and footer detection for page-based text."""

from __future__ import annotations

from collections import Counter


def repeated_edge_lines(page_texts: list[str], edge_line_count: int = 2) -> set[str]:
    """Return repeated top/bottom page lines likely to be headers or footers."""

    if len(page_texts) < 3:
        return set()
    counter: Counter[str] = Counter()
    for page_text in page_texts:
        lines = [line.strip() for line in page_text.splitlines() if line.strip()]
        edge_lines = lines[:edge_line_count] + lines[-edge_line_count:]
        counter.update(edge_lines)
    threshold = max(2, int(len(page_texts) * 0.6))
    return {line for line, count in counter.items() if count >= threshold}


def remove_repeated_edge_lines(page_text: str, repeated_lines: set[str]) -> str:
    """Remove detected repeated header/footer lines from one page."""

    if not repeated_lines:
        return page_text
    kept = [line for line in page_text.splitlines() if line.strip() not in repeated_lines]
    return "\n".join(kept)
