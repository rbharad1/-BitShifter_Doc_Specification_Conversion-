from hardware_spec_compiler.ast.models import ASTNodeType, DocumentAST
from hardware_spec_compiler.config.settings import CompilerConfig
from hardware_spec_compiler.orchestration.state import CompilationStatus
from hardware_spec_compiler.pipeline.compiler import HardwareSpecCompiler


def test_compile_txt_persists_valid_document_ast(tmp_path) -> None:
    source = tmp_path / "dma_spec.txt"
    source.write_text(
        "1 Overview\nDMA overview.\n\n2 Architecture\nDMA connects to SRAM.\n",
        encoding="utf-8",
    )
    compiler = HardwareSpecCompiler(CompilerConfig(output_dir=tmp_path / "output", _env_file=None))

    result = compiler.compile(source)

    assert result.status == CompilationStatus.PARTIAL_SUCCESS
    ast_path = result.output_directory / "intermediate" / "document_ast.json"
    document_ast = DocumentAST.model_validate_json(ast_path.read_text(encoding="utf-8"))
    sections = [node for node in document_ast.nodes if node.node_type == ASTNodeType.SECTION]
    assert [section.title for section in sections] == ["Overview", "Architecture"]
