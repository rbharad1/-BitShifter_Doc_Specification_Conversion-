"""Plain text document adapter."""

from __future__ import annotations

import re
from pathlib import Path

from hardware_spec_compiler.exceptions import DocumentParsingError
from hardware_spec_compiler.ingestion.base import (
    compute_content_hash,
    normalize_adapter_text,
    stable_document_id,
)
from hardware_spec_compiler.ingestion.models import (
    HeadingCandidate,
    NormalizedDocument,
    Paragraph,
    SourceFormat,
    SourceLocation,
    TextBlock,
)


class TextDocumentAdapter:
    """Parse TXT files into the normalized document contract."""

    def supports(self, path: Path) -> bool:
        """Return true for `.txt` files."""

        return path.suffix.lower() == ".txt"

    def parse(self, path: Path) -> NormalizedDocument:
        """Parse plain text, preserving line ranges and source order."""

        if not path.exists():
            raise DocumentParsingError(f"Document does not exist: {path}")

        raw_text = path.read_text(encoding="utf-8")
        content_hash = compute_content_hash(path)
        document_id = stable_document_id(path, content_hash)
        normalized_text = normalize_adapter_text(raw_text)
        paragraphs = self._paragraphs(raw_text, document_id)
        text_blocks = [
            TextBlock(
                id=f"{paragraph.id}-block",
                raw_text=paragraph.raw_text,
                normalized_text=paragraph.normalized_text,
                location=paragraph.location,
                order_index=paragraph.order_index,
            )
            for paragraph in paragraphs
        ]
        heading_candidates = self._heading_candidates(raw_text, document_id)

        return NormalizedDocument(
            document_id=document_id,
            title=path.stem,
            source_format=SourceFormat.TXT,
            source_path=path,
            content_hash=content_hash,
            metadata={"line_count": len(raw_text.splitlines())},
            paragraphs=paragraphs,
            text_blocks=text_blocks,
            heading_candidates=heading_candidates,
            raw_text=raw_text,
            normalized_text=normalized_text,
        )

    @staticmethod
    def _paragraphs(raw_text: str, document_id: str) -> list[Paragraph]:
        lines = raw_text.splitlines()
        paragraphs: list[Paragraph] = []
        buffer: list[str] = []
        start_line = 1

        def flush(end_line: int) -> None:
            if not buffer:
                return
            raw_paragraph = "\n".join(buffer)
            paragraphs.append(
                Paragraph(
                    id=f"p-{len(paragraphs) + 1}",
                    raw_text=raw_paragraph,
                    normalized_text=normalize_adapter_text(raw_paragraph),
                    location=SourceLocation(
                        document_id=document_id,
                        paragraph_index=len(paragraphs),
                        line_start=start_line,
                        line_end=end_line,
                    ),
                    order_index=len(paragraphs),
                )
            )

        for line_number, line in enumerate(lines, start=1):
            if line.strip():
                if not buffer:
                    start_line = line_number
                buffer.append(line)
                continue
            flush(line_number - 1)
            buffer = []
        flush(len(lines))
        return paragraphs

    @staticmethod
    def _heading_candidates(raw_text: str, document_id: str) -> list[HeadingCandidate]:
        candidates: list[HeadingCandidate] = []
        lines = raw_text.splitlines()
        for index, line in enumerate(lines):
            stripped = line.strip()
            if not stripped:
                continue
            numbered = re.match(r"^(?P<number>\d+(?:\.\d+)*)\s+(?P<title>\S.+)$", stripped)
            is_upper = (
                len(stripped) >= 4
                and stripped.upper() == stripped
                and any(c.isalpha() for c in stripped)
            )
            is_underlined = index + 1 < len(lines) and re.match(
                r"^[-=]{3,}\s*$",
                lines[index + 1],
            )
            if not (numbered or is_upper or is_underlined):
                continue
            level = numbered.group("number").count(".") + 1 if numbered else 1
            candidates.append(
                HeadingCandidate(
                    id=f"h-{len(candidates) + 1}",
                    text=stripped,
                    normalized_text=normalize_adapter_text(stripped),
                    level=level,
                    location=SourceLocation(
                        document_id=document_id,
                        line_start=index + 1,
                        line_end=index + 1,
                    ),
                    confidence=0.9 if numbered else 0.75,
                    detection_method="deterministic_txt",
                )
            )
        return candidates
