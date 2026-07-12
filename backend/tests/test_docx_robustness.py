from __future__ import annotations

from io import BytesIO

from docx import Document

from app.pipeline.service import PipelineService


def _build_docx_payload() -> bytes:
    doc = Document()
    doc.add_heading("SOC OVERVIEW", level=1)
    doc.add_paragraph("DMA uses AXI and interrupt controller.")

    doc.add_heading("Register Map", level=2)
    reg_table = doc.add_table(rows=2, cols=5)
    reg_table.cell(0, 0).text = "Register"
    reg_table.cell(0, 1).text = "Address"
    reg_table.cell(0, 2).text = "Reset"
    reg_table.cell(0, 3).text = "Access"
    reg_table.cell(0, 4).text = "Description"

    reg_table.cell(1, 0).text = "CTRL"
    reg_table.cell(1, 1).text = "0x00"
    reg_table.cell(1, 2).text = "0x0"
    reg_table.cell(1, 3).text = "rw"
    reg_table.cell(1, 4).text = "Control register"

    doc.add_heading("Signal Table", level=2)
    sig_table = doc.add_table(rows=2, cols=5)
    sig_table.cell(0, 0).text = "Signal"
    sig_table.cell(0, 1).text = "Direction"
    sig_table.cell(0, 2).text = "Type"
    sig_table.cell(0, 3).text = "Reset"
    sig_table.cell(0, 4).text = "Description"

    sig_table.cell(1, 0).text = "irq"
    sig_table.cell(1, 1).text = "out"
    sig_table.cell(1, 2).text = "logic"
    sig_table.cell(1, 3).text = "0x0"
    sig_table.cell(1, 4).text = "Interrupt"

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def test_docx_pipeline_handles_headings_and_tables() -> None:
    payload = _build_docx_payload()
    result = PipelineService().compile("robust.docx", payload)

    assert result.raw_document.metadata.source_format.value == "docx"
    assert any(node.title.lower().startswith("soc overview") for node in result.structure.nodes)
    assert len(result.hir.register_entries) >= 1
    assert len(result.hir.signal_entries) >= 1
    assert result.hir.register_entries[0].access in {"RW", "RO", "WO"}
