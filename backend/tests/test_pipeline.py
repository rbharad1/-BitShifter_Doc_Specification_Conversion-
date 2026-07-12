from app.pipeline.service import PipelineService


def test_txt_pipeline_builds_hir() -> None:
    sample = b"""
HSIE DEMO DOCUMENT

1 Overview
The controller uses AXI and DMA for data movement.

2 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control register
STATUS | 0x04 | 0x1 | RO | Status register

3 Timing Table
Signal | Min | Typ | Max | Units | Description
CLK_TO_OUT | 1 | 2 | 3 | ns | Clock to output delay

Revision History
v1.0 initial draft
""".strip()

    result = PipelineService().compile("demo.txt", sample)

    assert result.raw_document.metadata.page_count == 1
    assert any(node.title == "1 Overview" for node in result.structure.nodes)
    assert len(result.hir.register_entries) == 2
    assert any(entry.name == "CTRL" for entry in result.hir.register_entries)
    assert len(result.hir.timing_constraints) == 1
    assert any(object_item.kind.value == "boilerplate" for object_item in result.semantic_objects)
    assert any(entity.canonical_name == "axi" for entity in result.hir.entities)
    assert any(entity.canonical_name == "dma" for entity in result.hir.entities)
    assert len(result.hir.relationships) >= 1
