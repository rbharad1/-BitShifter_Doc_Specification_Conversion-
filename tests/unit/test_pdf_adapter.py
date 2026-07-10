import fitz

from hardware_spec_compiler.ingestion.models import SourceFormat
from hardware_spec_compiler.ingestion.pdf_adapter import PdfDocumentAdapter


def test_pdf_adapter_extracts_pages_text_blocks_and_coordinates(tmp_path) -> None:
    source = tmp_path / "dma.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "DMA Controller")
    page.insert_text((72, 96), "The DMA Controller transfers data to SRAM.")
    document.save(source)
    document.close()

    parsed = PdfDocumentAdapter().parse(source)

    assert parsed.source_format == SourceFormat.PDF
    assert parsed.metadata["page_count"] == 1
    assert parsed.pages[0].page_number == 1
    assert "DMA Controller" in parsed.raw_text
    assert parsed.text_blocks
    assert parsed.text_blocks[0].location.page_number == 1
    assert parsed.text_blocks[0].location.bounding_box is not None
