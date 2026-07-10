"""Deterministic heading detection and ordering."""

from __future__ import annotations

import re

from hardware_spec_compiler.ingestion.models import (
    HeadingCandidate,
    NormalizedDocument,
    SourceLocation,
)
from hardware_spec_compiler.normalization.text import normalize_text


def detect_heading_candidates(document: NormalizedDocument) -> list[HeadingCandidate]:
    """Return parser-provided headings plus deterministic paragraph fallbacks."""

    if document.heading_candidates:
        return sorted(document.heading_candidates, key=_heading_sort_key)

    candidates: list[HeadingCandidate] = []
    for paragraph in document.paragraphs:
        text = paragraph.normalized_text.strip()
        if not text:
            continue
        level = _heading_level(text)
        if level is None:
            continue
        candidates.append(
            HeadingCandidate(
                id=f"h-{len(candidates) + 1}",
                text=paragraph.raw_text,
                normalized_text=normalize_text(paragraph.raw_text),
                level=level,
                location=paragraph.location,
                confidence=0.8,
                detection_method="deterministic_paragraph",
            )
        )
    return candidates


def heading_path_title(text: str) -> str:
    """Remove leading heading numbering for readable section titles."""

    return re.sub(r"^\d+(?:\.\d+)*\s+", "", text).strip()


def location_sort_key(location: SourceLocation) -> tuple[int, int, int, int]:
    """Create a stable source ordering key from page/logical location fields."""

    return (
        location.page_number or 0,
        location.paragraph_index if location.paragraph_index is not None else 10**9,
        location.line_start or 0,
        location.row_index or 0,
    )


def _heading_sort_key(candidate: HeadingCandidate) -> tuple[int, int, int, int]:
    return location_sort_key(candidate.location)


def _heading_level(text: str) -> int | None:
    numbered = re.match(r"^(?P<number>\d+(?:\.\d+)*)\s+\S", text)
    if numbered:
        return numbered.group("number").count(".") + 1
    if len(text) >= 4 and text.upper() == text and any(character.isalpha() for character in text):
        return 1
    return None
