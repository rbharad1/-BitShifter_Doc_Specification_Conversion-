from __future__ import annotations

import io
import re
from dataclasses import dataclass

import pdfplumber
from docx import Document as DocxDocument

try:
    import fitz  # type: ignore
except Exception:  # pragma: no cover - optional dependency at import time
    fitz = None

try:
    import pytesseract  # type: ignore
    from PIL import Image
except Exception:  # pragma: no cover - optional dependency at import time
    pytesseract = None
    Image = None

from app.schemas import BlockKind, BoundingBox, DocumentMetadata, RawBlock, RawDocument, RawPage, SourceFormat
from app.config import DEFAULT_CONFIG, PipelineConfig


@dataclass(frozen=True)
class ParsedDocument:
    raw_document: RawDocument


class DocumentParser:
    def __init__(self, config: "PipelineConfig | None" = None) -> None:
        self.config = config or DEFAULT_CONFIG

    def parse(self, filename: str, payload: bytes) -> ParsedDocument:
        suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else "txt"
        if suffix == "pdf":
            return ParsedDocument(self._parse_pdf(filename, payload))
        if suffix in {"docx", "doc"}:
            return ParsedDocument(self._parse_docx(filename, payload))
        return ParsedDocument(self._parse_txt(filename, payload))

    def _parse_pdf(self, filename: str, payload: bytes) -> RawDocument:
        if fitz is None:
            raise RuntimeError("PyMuPDF is required for PDF parsing")

        warnings: list[str] = []
        pages: list[RawPage] = []
        pdf_doc = fitz.open(stream=payload, filetype="pdf")

        with pdfplumber.open(io.BytesIO(payload)) as plumber_doc:
            for page_index, page in enumerate(pdf_doc, start=1):
                pdf_page = plumber_doc.pages[page_index - 1] if page_index - 1 < len(plumber_doc.pages) else None
                page_blocks: list[RawBlock] = []
                page_dict = page.get_text("dict")
                for block_index, block in enumerate(page_dict.get("blocks", []), start=1):
                    block_type = block.get("type")
                    bbox = block.get("bbox", [0.0, 0.0, 0.0, 0.0])
                    if block_type == 0:
                        text_parts: list[str] = []
                        font_sizes: list[float] = []
                        for line in block.get("lines", []):
                            for span in line.get("spans", []):
                                text = span.get("text", "")
                                if text:
                                    text_parts.append(text)
                                size = span.get("size")
                                if isinstance(size, (int, float)):
                                    font_sizes.append(float(size))
                        page_blocks.append(
                            RawBlock(
                                id=f"p{page_index}_b{block_index}",
                                kind=BlockKind.text,
                                page=page_index,
                                text=" ".join(text_parts).strip(),
                                bbox=BoundingBox(x0=bbox[0], y0=bbox[1], x1=bbox[2], y1=bbox[3]),
                                font_sizes=font_sizes,
                                metadata={"source": "pymupdf"},
                            )
                        )
                    elif block_type == 1:
                        page_blocks.append(
                            RawBlock(
                                id=f"p{page_index}_b{block_index}",
                                kind=BlockKind.image,
                                page=page_index,
                                text="",
                                bbox=BoundingBox(x0=bbox[0], y0=bbox[1], x1=bbox[2], y1=bbox[3]),
                                metadata={"source": "pymupdf", "image": True},
                            )
                        )

                # Optional OCR fallback for scanned/very-low-text pages.
                page_text_length = sum(len(block.text.strip()) for block in page_blocks if block.kind == BlockKind.text)
                if (
                    self.config.pdf_ocr_fallback_enabled
                    and page_text_length < max(0, self.config.pdf_ocr_min_text_chars)
                ):
                    ocr_text = self._ocr_page(page)
                    if ocr_text:
                        page_blocks.append(
                            RawBlock(
                                id=f"p{page_index}_ocr",
                                kind=BlockKind.text,
                                page=page_index,
                                text=ocr_text,
                                bbox=BoundingBox(x0=0.0, y0=0.0, x1=float(page.rect.width), y1=float(page.rect.height)),
                                metadata={"source": "ocr_fallback", "ocr": True},
                            )
                        )
                    else:
                        warnings.append(
                            f"Page {page_index}: OCR fallback enabled but unavailable or produced no text."
                        )

                if pdf_page is not None:
                    if page_index <= max(0, self.config.pdf_table_max_pages):
                        try:
                            tables = pdf_page.extract_tables() or []
                        except Exception as exc:  # pragma: no cover - depends on PDF structure
                            tables = []
                            warnings.append(f"Page {page_index}: table extraction failed: {exc}")
                    else:
                        tables = []
                        if page_index == self.config.pdf_table_max_pages + 1:
                            warnings.append(
                                "Table extraction skipped beyond page "
                                f"{self.config.pdf_table_max_pages} to keep large-document compile responsive "
                                "(set HSIE_PDF_TABLE_MAX_PAGES to adjust)."
                            )
                    for table_index, table in enumerate(tables, start=1):
                        normalized_rows = [[cell.strip() if isinstance(cell, str) else "" for cell in row] for row in table if row]
                        if normalized_rows:
                            page_blocks.append(
                                RawBlock(
                                    id=f"p{page_index}_t{table_index}",
                                    kind=BlockKind.table,
                                    page=page_index,
                                    rows=normalized_rows,
                                    text="\n".join(" | ".join(row) for row in normalized_rows),
                                    metadata={"source": "pdfplumber"},
                                )
                            )

                pages.append(
                    RawPage(
                        number=page_index,
                        width=float(page.rect.width),
                        height=float(page.rect.height),
                        blocks=sorted(page_blocks, key=lambda block: (block.bbox.y0, block.bbox.x0)),
                    )
                )

        metadata = pdf_doc.metadata or {}
        return RawDocument(
            metadata=DocumentMetadata(
                filename=filename,
                source_format=SourceFormat.pdf,
                page_count=len(pages),
                title=metadata.get("title"),
                author=metadata.get("author"),
                subject=metadata.get("subject"),
                keywords=metadata.get("keywords"),
                created=metadata.get("creationDate"),
                modified=metadata.get("modDate"),
            ),
            pages=pages,
            warnings=warnings,
        )

    def _ocr_page(self, page: "fitz.Page") -> str:
        if pytesseract is None or Image is None:
            return ""
        try:
            pix = page.get_pixmap()
            image = Image.open(io.BytesIO(pix.tobytes("png")))
            text = str(pytesseract.image_to_string(image) or "")
            return text.strip()
        except Exception:  # pragma: no cover - environment/ocr dependent
            return ""

    def _parse_docx(self, filename: str, payload: bytes) -> RawDocument:
        doc = DocxDocument(io.BytesIO(payload))
        pages: list[RawPage] = [RawPage(number=1)]
        block_counter = 0

        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue
            block_counter += 1
            pages[0].blocks.append(
                RawBlock(
                    id=f"p1_b{block_counter}",
                    kind=BlockKind.text,
                    page=1,
                    text=text,
                    style_name=paragraph.style.name if paragraph.style is not None else None,
                    metadata={"source": "python-docx"},
                )
            )

        for table_index, table in enumerate(doc.tables, start=1):
            rows: list[list[str]] = []
            for row in table.rows:
                rows.append([cell.text.strip() for cell in row.cells])
            if rows:
                block_counter += 1
                pages[0].blocks.append(
                    RawBlock(
                        id=f"p1_t{table_index}",
                        kind=BlockKind.table,
                        page=1,
                        text="\n".join(" | ".join(row) for row in rows),
                        rows=rows,
                        metadata={"source": "python-docx"},
                    )
                )

        core_properties = doc.core_properties
        return RawDocument(
            metadata=DocumentMetadata(
                filename=filename,
                source_format=SourceFormat.docx,
                page_count=1,
                title=core_properties.title,
                author=core_properties.author,
                subject=core_properties.subject,
                keywords=core_properties.keywords,
                created=str(core_properties.created) if core_properties.created else None,
                modified=str(core_properties.modified) if core_properties.modified else None,
            ),
            pages=pages,
        )

    def _parse_txt(self, filename: str, payload: bytes) -> RawDocument:
        text = self._decode_text(payload)
        lines = text.splitlines()
        pages = [RawPage(number=1)]
        buffer: list[str] = []
        table_buffer: list[str] = []
        block_counter = 0

        def flush_buffer(line_number: int | None = None) -> None:
            nonlocal block_counter
            if not buffer:
                return
            block_counter += 1
            content = " ".join(part.strip() for part in buffer if part.strip()).strip()
            if content:
                pages[0].blocks.append(
                    RawBlock(
                        id=f"p1_b{block_counter}",
                        kind=BlockKind.text,
                        page=1,
                        text=content,
                        line_number=line_number,
                        metadata={"source": "plain-text"},
                    )
                )
            buffer.clear()

        def flush_table(line_number: int | None = None) -> None:
            nonlocal block_counter
            if not table_buffer:
                return
            rows = [self._split_table_row(row) for row in table_buffer if row.strip() and not self._looks_like_table_separator(row)]
            rows = [row for row in rows if any(cell.strip() for cell in row)]
            if rows:
                block_counter += 1
                pages[0].blocks.append(
                    RawBlock(
                        id=f"p1_t{block_counter}",
                        kind=BlockKind.table,
                        page=1,
                        text="\n".join(" | ".join(row) for row in rows),
                        rows=rows,
                        line_number=line_number,
                        metadata={"source": "plain-text", "layout": "pipe-table"},
                    )
                )
            table_buffer.clear()

        for index, line in enumerate(lines, start=1):
            if not line.strip():
                flush_buffer(index - 1)
                flush_table(index - 1)
                continue
            if self._looks_like_table_line(line):
                flush_buffer(index - 1)
                table_buffer.append(line)
                continue
            if table_buffer:
                flush_table(index - 1)
            if self._looks_like_heading(line):
                flush_buffer(index - 1)
                block_counter += 1
                pages[0].blocks.append(
                    RawBlock(
                        id=f"p1_b{block_counter}",
                        kind=BlockKind.text,
                        page=1,
                        text=line.strip(),
                        line_number=index,
                        metadata={"source": "plain-text", "line_role": "heading"},
                    )
                )
                continue
            buffer.append(line)

        flush_buffer(len(lines))
        flush_table(len(lines))
        return RawDocument(
            metadata=DocumentMetadata(
                filename=filename,
                source_format=SourceFormat.txt,
                page_count=1,
            ),
            pages=pages,
        )

    @staticmethod
    def _decode_text(payload: bytes) -> str:
        for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                return payload.decode(encoding)
            except UnicodeDecodeError:
                continue
        return payload.decode("utf-8", errors="replace")

    @staticmethod
    def _looks_like_heading(line: str) -> bool:
        stripped = line.strip()
        if not stripped:
            return False
        if stripped.startswith("#"):
            return True
        if re.match(r"^\d+(?:\.\d+)*\s+[A-Z][A-Za-z0-9\-/,: ]+$", stripped):
            return True
        if len(stripped.split()) <= 8 and stripped.upper() == stripped and any(ch.isalpha() for ch in stripped):
            return True
        return False

    @staticmethod
    def _looks_like_table_line(line: str) -> bool:
        stripped = line.strip()
        return "|" in stripped and len(stripped.split("|")) >= 3

    @staticmethod
    def _looks_like_table_separator(line: str) -> bool:
        stripped = line.strip()
        return bool(re.match(r"^[:\-|\s]+$", stripped))

    @staticmethod
    def _split_table_row(line: str) -> list[str]:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        return cells
