"""Microsoft Word DOCX document adapter."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument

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
    Table,
    TableCell,
    TextBlock,
)


class DocxDocumentAdapter:
    """Parse DOCX files while preserving paragraph and table ordering."""

    def supports(self, path: Path) -> bool:
        """Return true for `.docx` files."""

        return path.suffix.lower() == ".docx"

    def parse(self, path: Path) -> NormalizedDocument:
        """Parse a DOCX document into normalized paragraphs, headings, and tables."""

        if not path.exists():
            raise DocumentParsingError(f"Document does not exist: {path}")

        content_hash = compute_content_hash(path)
        document_id = stable_document_id(path, content_hash)
        document = Document(str(path))
        paragraphs: list[Paragraph] = []
        heading_candidates: list[HeadingCandidate] = []
        raw_parts: list[str] = []

        for paragraph_index, docx_paragraph in enumerate(document.paragraphs):
            raw_text = docx_paragraph.text
            if not raw_text.strip():
                continue
            raw_parts.append(raw_text)
            location = SourceLocation(document_id=document_id, paragraph_index=paragraph_index)
            normalized_text = normalize_adapter_text(raw_text)
            paragraph = Paragraph(
                id=f"p-{len(paragraphs) + 1}",
                raw_text=raw_text,
                normalized_text=normalized_text,
                location=location,
                order_index=len(paragraphs),
            )
            paragraphs.append(paragraph)
            style_name = docx_paragraph.style.name if docx_paragraph.style is not None else ""
            if style_name.startswith("Heading"):
                level = _heading_level(style_name)
                heading_candidates.append(
                    HeadingCandidate(
                        id=f"h-{len(heading_candidates) + 1}",
                        text=raw_text,
                        normalized_text=normalized_text,
                        level=level,
                        location=location,
                        confidence=1.0,
                        detection_method="docx_style",
                    )
                )

        tables = _extract_tables(document, document_id, len(paragraphs))
        for table in tables:
            table_text = "\n".join(cell.raw_text for cell in table.cells if cell.raw_text)
            if table_text:
                raw_parts.append(table_text)
        raw_text = "\n\n".join(raw_parts)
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

        return NormalizedDocument(
            document_id=document_id,
            title=document.core_properties.title or path.stem,
            source_format=SourceFormat.DOCX,
            source_path=path,
            content_hash=content_hash,
            metadata={
                "paragraph_count": len(document.paragraphs),
                "table_count": len(document.tables),
            },
            paragraphs=paragraphs,
            text_blocks=text_blocks,
            tables=tables,
            heading_candidates=heading_candidates,
            raw_text=raw_text,
            normalized_text=normalize_adapter_text(raw_text),
        )


def _heading_level(style_name: str) -> int:
    suffix = style_name.removeprefix("Heading").strip()
    return int(suffix) if suffix.isdigit() else 1


def _extract_tables(document: DocxDocument, document_id: str, order_offset: int) -> list[Table]:
    tables: list[Table] = []
    for table_index, docx_table in enumerate(document.tables):
        cells: list[TableCell] = []
        headers = (
            [normalize_adapter_text(cell.text) for cell in docx_table.rows[0].cells]
            if docx_table.rows
            else []
        )
        for row_index, row in enumerate(docx_table.rows):
            for column_index, cell in enumerate(row.cells):
                raw_text = cell.text
                column_name = (
                    headers[column_index] if row_index > 0 and column_index < len(headers) else None
                )
                cells.append(
                    TableCell(
                        row_index=row_index,
                        column_index=column_index,
                        column_name=column_name,
                        raw_text=raw_text,
                        normalized_text=normalize_adapter_text(raw_text),
                    )
                )
        tables.append(
            Table(
                id=f"table-{table_index + 1}",
                cells=cells,
                location=SourceLocation(
                    document_id=document_id,
                    table_id=f"table-{table_index + 1}",
                ),
                order_index=order_offset + table_index,
            )
        )
    return tables
