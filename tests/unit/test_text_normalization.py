from hardware_spec_compiler.normalization.headers_footers import (
    remove_repeated_edge_lines,
    repeated_edge_lines,
)
from hardware_spec_compiler.normalization.text import normalize_text


def test_normalize_text_repairs_common_document_artifacts() -> None:
    raw = "The micro-\narchitecture uses DMA\u2013AXI links\ncontinued prose\n\n\u2022 item"

    assert (
        normalize_text(raw) == "The microarchitecture uses DMA-AXI links continued prose\n\n- item"
    )


def test_repeated_edge_lines_detects_headers_and_footers() -> None:
    pages = [
        "Spec Title\nbody one\nConfidential\nPage 1",
        "Spec Title\nbody two\nConfidential\nPage 2",
        "Spec Title\nbody three\nConfidential\nPage 3",
    ]

    repeated = repeated_edge_lines(pages, edge_line_count=1)

    assert repeated == {"Spec Title"}
    assert remove_repeated_edge_lines(pages[0], repeated) == "body one\nConfidential\nPage 1"
