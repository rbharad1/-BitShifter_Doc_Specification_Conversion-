"""Common normalized document models returned by all adapters."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hardware_spec_compiler.ir.models import BoundingBox


class SourceFormat(StrEnum):
    """Supported source document formats."""

    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"


class SourceLocation(BaseModel):
    """Logical or page-based source location for extracted content."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    page_number: int | None = Field(default=None, ge=1)
    section_path: list[str] = Field(default_factory=list)
    paragraph_index: int | None = Field(default=None, ge=0)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    table_id: str | None = None
    row_index: int | None = Field(default=None, ge=0)
    column_name: str | None = None
    bounding_box: BoundingBox | None = None

    @model_validator(mode="after")
    def validate_line_range(self) -> SourceLocation:
        """Require ordered line ranges when both line endpoints are available."""

        if (
            self.line_start is not None
            and self.line_end is not None
            and self.line_end < self.line_start
        ):
            raise ValueError("line_end must be greater than or equal to line_start")
        return self


class TextBlock(BaseModel):
    """Normalized text block with raw content and source location."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    raw_text: str
    normalized_text: str
    location: SourceLocation
    font_size: float | None = None
    font_name: str | None = None
    is_bold: bool | None = None
    order_index: int = Field(ge=0)


class Paragraph(BaseModel):
    """Paragraph or logical text unit extracted in source order."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    raw_text: str
    normalized_text: str
    location: SourceLocation
    order_index: int = Field(ge=0)


class TableCell(BaseModel):
    """Single normalized table cell."""

    model_config = ConfigDict(extra="forbid")

    row_index: int = Field(ge=0)
    column_index: int = Field(ge=0)
    column_name: str | None = None
    raw_text: str
    normalized_text: str


class Table(BaseModel):
    """Table extracted from a document source."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    cells: list[TableCell] = Field(default_factory=list)
    location: SourceLocation
    order_index: int = Field(ge=0)


class FigureReference(BaseModel):
    """Figure or embedded image placeholder with optional caption."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    caption: str | None = None
    location: SourceLocation
    order_index: int = Field(ge=0)


class HeadingCandidate(BaseModel):
    """Deterministic or parser-provided heading candidate."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    normalized_text: str = Field(min_length=1)
    level: int | None = Field(default=None, ge=1)
    location: SourceLocation
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    detection_method: str = Field(min_length=1)


class Page(BaseModel):
    """Page-level content for page-based formats."""

    model_config = ConfigDict(extra="forbid")
    page_number: int = Field(ge=1)
    raw_text: str = ""
    normalized_text: str = ""
    text_blocks: list[TextBlock] = Field(default_factory=list)


class NormalizedDocument(BaseModel):
    """Common output contract for all document adapters."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    source_format: SourceFormat
    source_path: Path
    content_hash: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    pages: list[Page] = Field(default_factory=list)
    paragraphs: list[Paragraph] = Field(default_factory=list)
    text_blocks: list[TextBlock] = Field(default_factory=list)
    tables: list[Table] = Field(default_factory=list)
    figures: list[FigureReference] = Field(default_factory=list)
    heading_candidates: list[HeadingCandidate] = Field(default_factory=list)
    raw_text: str = ""
    normalized_text: str = ""
