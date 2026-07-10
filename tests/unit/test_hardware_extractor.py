from hardware_spec_compiler.ast.builder import DocumentASTBuilder
from hardware_spec_compiler.extraction.hardware import DeterministicHardwareExtractor
from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter
from hardware_spec_compiler.normalization.document import normalize_document


def test_hardware_extractor_collects_deterministic_facts_from_ast(tmp_path) -> None:
    source = tmp_path / "dma.txt"
    source.write_text(
        "1 Architecture\n"
        "input AWADDR[39:0] connects to DMA. core_clk runs at 500 MHz. "
        "RESET_N resets the module. REQ-DMA-042 The DMA shall complete reset. "
        "CTRL lives at 0x1000.\n",
        encoding="utf-8",
    )
    document = normalize_document(TextDocumentAdapter().parse(source))
    document_ast = DocumentASTBuilder().build(document)

    result = DeterministicHardwareExtractor().extract(document_ast)

    assert result.addresses[0].value == 0x1000
    assert result.signal_widths[0].width == 40
    assert result.frequencies[0].hz == 500_000_000
    assert result.resets[0].name == "RESET_N"
    assert result.clocks[0].name == "core_clk"
    assert result.signals[0].direction == "input"
    assert result.requirements[0].identifier == "REQ-DMA-042"
