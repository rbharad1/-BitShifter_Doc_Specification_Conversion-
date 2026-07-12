from app.pipeline.service import PipelineService


def test_object_index_and_deterministic_retrieval() -> None:
    sample = b"""
HSIE INDEX SAMPLE

1 Overview
DMA module uses AXI bus for data movement.

2 Register Table
Register | Address | Reset | Access | Description
DMA_CTRL | 0x00 | 0x0 | RW | DMA control register

3 Signal Table
Signal | Direction | Type | Reset | Description
axi_ready | output | logic | 0 | AXI ready indicator
""".strip()

    service = PipelineService()
    result = service.compile("index_sample.txt", sample)

    assert result.object_index.total_objects > 0
    assert result.object_index.records
    assert result.object_index.section_to_object_ids

    hits = service.retrieve_from_result(result, query="dma axi", top_k=5)
    assert hits
    assert any("dma" in hit.matched_terms or "axi" in hit.matched_terms for hit in hits)
    assert all(hit.score > 0 for hit in hits)
