"""Document adapter protocol and adapter selection."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Protocol

from hardware_spec_compiler.exceptions import UnsupportedDocumentError
from hardware_spec_compiler.ingestion.models import NormalizedDocument


class DocumentAdapter(Protocol):
    """Parser interface implemented by all document source adapters."""

    def supports(self, path: Path) -> bool:
        """Return whether this adapter can parse the path."""

    def parse(self, path: Path) -> NormalizedDocument:
        """Parse a document into the common normalized representation."""


def compute_content_hash(path: Path) -> str:
    """Compute a stable SHA-256 hash for a source file."""

    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_document_id(path: Path, content_hash: str) -> str:
    """Create a stable document ID from filename and content hash."""

    normalized_stem = re.sub(r"[^a-zA-Z0-9]+", "-", path.stem).strip("-").lower()
    stem = normalized_stem or "document"
    return f"doc-{stem}-{content_hash[:12]}"


def normalize_adapter_text(text: str) -> str:
    """Apply minimal whitespace normalization while preserving source content separately."""

    return re.sub(r"[ \t]+", " ", text.replace("\r\n", "\n").replace("\r", "\n")).strip()


class DocumentAdapterRegistry:
    """Select the first adapter that supports a source path."""

    def __init__(self, adapters: list[DocumentAdapter]) -> None:
        self._adapters = adapters

    def parse(self, path: str | Path) -> NormalizedDocument:
        """Parse a supported path with the matching adapter."""

        source_path = Path(path)
        for adapter in self._adapters:
            if adapter.supports(source_path):
                return adapter.parse(source_path)
        raise UnsupportedDocumentError(f"Unsupported document extension: {source_path.suffix}")
