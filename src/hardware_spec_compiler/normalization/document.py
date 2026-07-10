"""Normalize complete documents while preserving raw extracted content."""

from hardware_spec_compiler.ingestion.models import NormalizedDocument, Page, Paragraph, TextBlock
from hardware_spec_compiler.normalization.headers_footers import (
    remove_repeated_edge_lines,
    repeated_edge_lines,
)
from hardware_spec_compiler.normalization.tables import normalize_table
from hardware_spec_compiler.normalization.text import normalize_text


def normalize_document(document: NormalizedDocument) -> NormalizedDocument:
    """Return a normalized copy of an ingested document."""

    repeated_lines = repeated_edge_lines([page.raw_text for page in document.pages])
    pages = [
        Page(
            page_number=page.page_number,
            raw_text=page.raw_text,
            normalized_text=normalize_text(
                remove_repeated_edge_lines(page.raw_text, repeated_lines)
            ),
            text_blocks=[_normalize_text_block(block) for block in page.text_blocks],
        )
        for page in document.pages
    ]
    paragraphs = [_normalize_paragraph(paragraph) for paragraph in document.paragraphs]
    text_blocks = [_normalize_text_block(block) for block in document.text_blocks]
    normalized_text = normalize_text("\n\n".join(page.normalized_text for page in pages))
    if not normalized_text:
        normalized_text = normalize_text(document.raw_text)
    return document.model_copy(
        update={
            "pages": pages,
            "paragraphs": paragraphs,
            "text_blocks": text_blocks,
            "tables": [normalize_table(table) for table in document.tables],
            "normalized_text": normalized_text,
            "metadata": {
                **document.metadata,
                "removed_repeated_edge_lines": sorted(repeated_lines),
            },
        }
    )


def _normalize_paragraph(paragraph: Paragraph) -> Paragraph:
    return paragraph.model_copy(update={"normalized_text": normalize_text(paragraph.raw_text)})


def _normalize_text_block(text_block: TextBlock) -> TextBlock:
    return text_block.model_copy(update={"normalized_text": normalize_text(text_block.raw_text)})
