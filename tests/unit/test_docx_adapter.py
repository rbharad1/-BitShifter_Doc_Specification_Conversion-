from docx import Document

from hardware_spec_compiler.ingestion.docx_adapter import DocxDocumentAdapter
from hardware_spec_compiler.ingestion.models import SourceFormat


def test_docx_adapter_extracts_headings_paragraphs_and_tables(tmp_path) -> None:
    source = tmp_path / "registers.docx"
    document = Document()
    document.core_properties.title = "Register Spec"
    document.add_heading("Register Description", level=1)
    document.add_paragraph("CTRL register configures the DMA Controller.")
    table = document.add_table(rows=2, cols=3)
    table.cell(0, 0).text = "Field"
    table.cell(0, 1).text = "Bits"
    table.cell(0, 2).text = "Access"
    table.cell(1, 0).text = "ENABLE"
    table.cell(1, 1).text = "[0]"
    table.cell(1, 2).text = "RW"
    document.save(source)

    parsed = DocxDocumentAdapter().parse(source)

    assert parsed.source_format == SourceFormat.DOCX
    assert parsed.title == "Register Spec"
    assert parsed.heading_candidates[0].text == "Register Description"
    assert parsed.heading_candidates[0].level == 1
    assert len(parsed.paragraphs) == 2
    assert len(parsed.tables) == 1
    data_cells = [cell for cell in parsed.tables[0].cells if cell.row_index == 1]
    assert [cell.column_name for cell in data_cells] == ["Field", "Bits", "Access"]
