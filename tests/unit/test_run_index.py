from hardware_spec_compiler.config.settings import CompilerConfig
from hardware_spec_compiler.pipeline.compiler import HardwareSpecCompiler
from hardware_spec_compiler.pipeline.run_index import RunIndex


def test_compiler_records_run_index_with_artifacts(tmp_path) -> None:
    source = tmp_path / "example.txt"
    source.write_text("1 Overview\nDMA Controller uses AWADDR[39:0].\n", encoding="utf-8")
    compiler = HardwareSpecCompiler(CompilerConfig(output_dir=tmp_path / "runs", _env_file=None))

    result = compiler.compile(source)

    index = RunIndex(tmp_path / "runs")
    record = index.get_run(result.run_id)
    assert record is not None
    assert record.status == result.status
    assert "hardware_spec.json" in record.artifacts
    assert "structured_markdown.md" in record.artifacts
    assert index.artifact_path(result.run_id, "structured_markdown.md") is not None
    assert index.artifact_path(result.run_id, "../structured_markdown.md") is None
