"""Document ingestion exports."""

from hardware_spec_compiler.ingestion.base import DocumentAdapter, DocumentAdapterRegistry
from hardware_spec_compiler.ingestion.docx_adapter import DocxDocumentAdapter
from hardware_spec_compiler.ingestion.models import NormalizedDocument, SourceFormat
from hardware_spec_compiler.ingestion.pdf_adapter import PdfDocumentAdapter
from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter


def default_adapter_registry() -> DocumentAdapterRegistry:
    """Return the default adapter registry for all supported document formats."""

    return DocumentAdapterRegistry(
        adapters=[PdfDocumentAdapter(), DocxDocumentAdapter(), TextDocumentAdapter()]
    )


__all__ = [
    "DocumentAdapter",
    "DocumentAdapterRegistry",
    "DocxDocumentAdapter",
    "NormalizedDocument",
    "PdfDocumentAdapter",
    "SourceFormat",
    "TextDocumentAdapter",
    "default_adapter_registry",
]
