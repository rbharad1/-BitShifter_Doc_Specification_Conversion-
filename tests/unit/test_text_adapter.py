from hardware_spec_compiler.ingestion.models import SourceFormat
from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter


def test_text_adapter_extracts_paragraphs_headings_and_line_provenance(tmp_path) -> None:
    source = tmp_path / "dma_spec.txt"
    source.write_text(
        "1 Overview\n"
        "The DMA Controller moves data.\n"
        "\n"
        "CLOCK AND RESET ARCHITECTURE\n"
        "core_clk is 500 MHz.\n",
        encoding="utf-8",
    )

    document = TextDocumentAdapter().parse(source)

    assert document.source_format == SourceFormat.TXT
    assert document.title == "dma_spec"
    assert len(document.paragraphs) == 2
    assert document.paragraphs[0].location.line_start == 1
    assert document.paragraphs[0].location.line_end == 2
    assert [heading.normalized_text for heading in document.heading_candidates] == [
        "1 Overview",
        "CLOCK AND RESET ARCHITECTURE",
    ]
    assert document.raw_text != document.normalized_text
