"""PDF document adapter using native extraction first."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import fitz
import pdfplumber

from hardware_spec_compiler.exceptions import DocumentParsingError
from hardware_spec_compiler.ingestion.base import (
    compute_content_hash,
    normalize_adapter_text,
    stable_document_id,
)
from hardware_spec_compiler.ingestion.models import (
    NormalizedDocument,
    Page,
    Paragraph,
    SourceFormat,
    SourceLocation,
    Table,
    TableCell,
    TextBlock,
)
from hardware_spec_compiler.ir.models import BoundingBox


class PdfDocumentAdapter:
    """Parse PDFs into page-aware normalized content using native text layers."""

    def supports(self, path: Path) -> bool:
        """Return true for `.pdf` files."""

        return path.suffix.lower() == ".pdf"

    def parse(self, path: Path) -> NormalizedDocument:
        """Parse a PDF with PyMuPDF text blocks and pdfplumber tables."""

        if not path.exists():
            raise DocumentParsingError(f"Document does not exist: {path}")

        content_hash = compute_content_hash(path)
        document_id = stable_document_id(path, content_hash)
        pages, text_blocks = _extract_pages_and_blocks(path, document_id)
        tables = _extract_tables(path, document_id, len(text_blocks))
        raw_text = "\n\n".join(page.raw_text for page in pages if page.raw_text)
        paragraphs = [
            Paragraph(
                id=f"p-{index + 1}",
                raw_text=block.raw_text,
                normalized_text=block.normalized_text,
                location=block.location,
                order_index=index,
            )
            for index, block in enumerate(text_blocks)
            if block.normalized_text
        ]

        return NormalizedDocument(
            document_id=document_id,
            title=path.stem,
            source_format=SourceFormat.PDF,
            source_path=path,
            content_hash=content_hash,
            metadata={"page_count": len(pages), "native_text_blocks": len(text_blocks)},
            pages=pages,
            paragraphs=paragraphs,
            text_blocks=text_blocks,
            tables=tables,
            raw_text=raw_text,
            normalized_text=normalize_adapter_text(raw_text),
        )


def _extract_pages_and_blocks(path: Path, document_id: str) -> tuple[list[Page], list[TextBlock]]:
    pages: list[Page] = []
    text_blocks: list[TextBlock] = []
    try:
        with fitz.open(path) as document:
            for page_index, page in enumerate(document, start=1):
                blocks = page.get_text("dict").get("blocks", [])
                page_blocks: list[TextBlock] = []
                for block in blocks:
                    if block.get("type") != 0:
                        continue
                    text, font_size, font_name, is_bold = _block_text_and_font(block)
                    if not text.strip():
                        continue
                    location = SourceLocation(
                        document_id=document_id,
                        page_number=page_index,
                        bounding_box=_bounding_box(block.get("bbox")),
                    )
                    text_block = TextBlock(
                        id=f"page-{page_index}-block-{len(page_blocks) + 1}",
                        raw_text=text,
                        normalized_text=normalize_adapter_text(text),
                        location=location,
                        font_size=font_size,
                        font_name=font_name,
                        is_bold=is_bold,
                        order_index=len(text_blocks),
                    )
                    page_blocks.append(text_block)
                    text_blocks.append(text_block)
                raw_page_text = page.get_text("text")
                pages.append(
                    Page(
                        page_number=page_index,
                        raw_text=raw_page_text,
                        normalized_text=normalize_adapter_text(raw_page_text),
                        text_blocks=page_blocks,
                    )
                )
    except Exception as exc:  # pragma: no cover - library exceptions vary by PDF shape
        raise DocumentParsingError(f"Failed to parse PDF {path}: {exc}") from exc
    return pages, text_blocks


def _block_text_and_font(
    block: dict[str, Any],
) -> tuple[str, float | None, str | None, bool | None]:
    lines: list[str] = []
    font_sizes: list[float] = []
    font_names: list[str] = []
    bold_flags: list[bool] = []
    for line in block.get("lines", []):
        spans = line.get("spans", [])
        line_text = "".join(span.get("text", "") for span in spans)
        if line_text:
            lines.append(line_text)
        for span in spans:
            if "size" in span:
                font_sizes.append(float(span["size"]))
            if span.get("font"):
                font_names.append(str(span["font"]))
                bold_flags.append("bold" in str(span["font"]).lower())
    font_size = max(font_sizes) if font_sizes else None
    font_name = font_names[0] if font_names else None
    is_bold = any(bold_flags) if bold_flags else None
    return "\n".join(lines), font_size, font_name, is_bold


def _bounding_box(raw_bbox: object) -> BoundingBox | None:
    if not isinstance(raw_bbox, (list, tuple)) or len(raw_bbox) != 4:
        return None
    return BoundingBox(
        x0=float(raw_bbox[0]),
        y0=float(raw_bbox[1]),
        x1=float(raw_bbox[2]),
        y1=float(raw_bbox[3]),
    )


def _extract_tables(path: Path, document_id: str, order_offset: int) -> list[Table]:
    tables: list[Table] = []
    try:
        with pdfplumber.open(path) as document:
            for page_index, page in enumerate(document.pages, start=1):
                for page_table_index, table_rows in enumerate(page.extract_tables() or [], start=1):
                    cells: list[TableCell] = []
                    headers = (
                        [normalize_adapter_text(cell or "") for cell in table_rows[0]]
                        if table_rows
                        else []
                    )
                    for row_index, row in enumerate(table_rows):
                        for column_index, cell_text in enumerate(row):
                            raw_text = cell_text or ""
                            column_name = (
                                headers[column_index]
                                if row_index > 0 and column_index < len(headers)
                                else None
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
                    table_id = f"page-{page_index}-table-{page_table_index}"
                    tables.append(
                        Table(
                            id=table_id,
                            cells=cells,
                            location=SourceLocation(
                                document_id=document_id,
                                page_number=page_index,
                                table_id=table_id,
                            ),
                            order_index=order_offset + len(tables),
                        )
                    )
    except Exception:
        return tables
    return tables
