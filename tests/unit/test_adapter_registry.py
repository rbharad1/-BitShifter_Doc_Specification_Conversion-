import pytest

from hardware_spec_compiler.exceptions import UnsupportedDocumentError
from hardware_spec_compiler.ingestion import default_adapter_registry
from hardware_spec_compiler.ingestion.models import SourceFormat


def test_default_registry_parses_supported_text_file(tmp_path) -> None:
    source = tmp_path / "spec.txt"
    source.write_text("1 Overview\nDMA Controller\n", encoding="utf-8")

    document = default_adapter_registry().parse(source)

    assert document.source_format == SourceFormat.TXT


def test_default_registry_rejects_unsupported_extension(tmp_path) -> None:
    source = tmp_path / "spec.md"
    source.write_text("# Spec\n", encoding="utf-8")

    with pytest.raises(UnsupportedDocumentError):
        default_adapter_registry().parse(source)
