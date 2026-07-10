"""Deterministic text normalization helpers."""

from __future__ import annotations

import re

UNICODE_REPLACEMENTS: dict[str, str] = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u2212": "-",
    "\u00a0": " ",
    "\u2022": "-",
    "\u25e6": "-",
    "\u25aa": "-",
}


def normalize_unicode_variants(text: str) -> str:
    """Replace common punctuation and bullet variants with ASCII equivalents."""

    normalized = text
    for source, replacement in UNICODE_REPLACEMENTS.items():
        normalized = normalized.replace(source, replacement)
    return normalized


def repair_hyphenated_line_breaks(text: str) -> str:
    """Join words split by a hyphen at a line boundary."""

    return re.sub(r"(?<=[A-Za-z])-[ \t]*\n[ \t]*(?=[a-z])", "", text)


def repair_wrapped_lines(text: str) -> str:
    """Join prose lines that were wrapped inside the same paragraph."""

    lines = text.split("\n")
    repaired: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not repaired or not stripped:
            repaired.append(stripped)
            continue
        previous = repaired[-1]
        if _should_join_wrapped_line(previous, stripped):
            repaired[-1] = f"{previous} {stripped}"
        else:
            repaired.append(stripped)
    return "\n".join(repaired)


def collapse_excess_whitespace(text: str) -> str:
    """Collapse repeated spaces while preserving paragraph boundaries."""

    normalized_lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    collapsed = "\n".join(normalized_lines)
    return re.sub(r"\n{3,}", "\n\n", collapsed).strip()


def normalize_text(text: str) -> str:
    """Run deterministic text normalization without overwriting raw content."""

    normalized = normalize_unicode_variants(text)
    normalized = repair_hyphenated_line_breaks(normalized)
    normalized = repair_wrapped_lines(normalized)
    return collapse_excess_whitespace(normalized)


def _should_join_wrapped_line(previous: str, current: str) -> bool:
    if not previous or not current:
        return False
    if previous.endswith((".", ":", ";", "|")):
        return False
    if re.match(r"^[-*]\s+", current):
        return False
    if re.match(r"^\d+(?:\.\d+)*\s+\S", current):
        return False
    return not (current.upper() == current and any(character.isalpha() for character in current))
