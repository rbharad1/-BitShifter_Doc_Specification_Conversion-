from hardware_spec_compiler.ast.builder import DocumentASTBuilder
from hardware_spec_compiler.ast.models import ASTNodeType
from hardware_spec_compiler.ingestion.text_adapter import TextDocumentAdapter


def test_ast_builder_constructs_parent_child_section_hierarchy(tmp_path) -> None:
    source = tmp_path / "dma.txt"
    source.write_text(
        "1 Overview\n"
        "DMA overview text.\n\n"
        "2 Architecture\n"
        "Architecture text.\n\n"
        "2.1 DMA Controller\n"
        "The DMA Controller transfers data.\n",
        encoding="utf-8",
    )
    document = TextDocumentAdapter().parse(source)

    ast = DocumentASTBuilder().build(document)

    sections = [node for node in ast.nodes if node.node_type == ASTNodeType.SECTION]
    assert [section.title for section in sections] == [
        "Overview",
        "Architecture",
        "DMA Controller",
    ]
    architecture = sections[1]
    dma_controller = sections[2]
    assert dma_controller.parent_id == architecture.id
    assert dma_controller.id in architecture.child_ids
    paragraphs = [node for node in ast.nodes if node.node_type == ASTNodeType.PARAGRAPH]
    assert paragraphs[-1].parent_id == dma_controller.id


def test_ast_builder_uses_uppercase_heading_fallback(tmp_path) -> None:
    source = tmp_path / "clock.txt"
    source.write_text("CLOCK AND RESET ARCHITECTURE\ncore_clk is 500 MHz.\n", encoding="utf-8")
    document = TextDocumentAdapter().parse(source)

    ast = DocumentASTBuilder().build(document)

    sections = [node for node in ast.nodes if node.node_type == ASTNodeType.SECTION]
    assert sections[0].title == "CLOCK AND RESET ARCHITECTURE"
