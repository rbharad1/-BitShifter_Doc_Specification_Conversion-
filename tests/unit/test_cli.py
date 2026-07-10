from typer.testing import CliRunner

from hardware_spec_compiler.cli import app
from hardware_spec_compiler.evaluation.models import GoldAnnotation, GoldEntity
from hardware_spec_compiler.ir.models import (
    DocumentMetadata,
    HardwareEntity,
    HardwareSpecIR,
    SourceReference,
    VerificationStatus,
)
from hardware_spec_compiler.ontology.entity_types import EntityType


def test_cli_compile_lists_and_shows_run(tmp_path) -> None:
    runner = CliRunner()
    source = tmp_path / "example.txt"
    source.write_text("1 Overview\nDMA uses AWADDR[39:0].\n", encoding="utf-8")
    output = tmp_path / "runs"

    compile_result = runner.invoke(app, ["compile", str(source), "--output", str(output)])

    assert compile_result.exit_code == 0
    assert "PARTIAL_SUCCESS" in compile_result.stdout

    runs_result = runner.invoke(app, ["runs", "--output", str(output)])
    assert runs_result.exit_code == 0
    assert "structured_markdown.md" in runs_result.stdout

    run_id = runs_result.stdout.split('"run_id": "', maxsplit=1)[1].split('"', maxsplit=1)[0]
    show_result = runner.invoke(app, ["show", run_id, "--output", str(output)])
    artifact_result = runner.invoke(
        app, ["artifact", run_id, "structured_markdown.md", "--output", str(output)]
    )

    assert show_result.exit_code == 0
    assert run_id in show_result.stdout
    assert artifact_result.exit_code == 0
    assert "structured_markdown.md" in artifact_result.stdout


def test_cli_evaluate_writes_reports(tmp_path) -> None:
    runner = CliRunner()
    source_ref = SourceReference(
        document_id="doc-1",
        line_start=1,
        line_end=1,
        evidence_text="DMA is present.",
        source_hash="hash",
    )
    ir = HardwareSpecIR(
        document=DocumentMetadata(
            id="doc-1",
            title="Demo",
            source_format="txt",
            source_hash="hash",
            page_count=0,
        ),
        entities=[
            HardwareEntity(
                id="ent-dma",
                type=EntityType.MODULE,
                name="DMA",
                canonical_name="DMA",
                source_refs=[source_ref],
                confidence=1.0,
                verification_status=VerificationStatus.VERIFIED,
            )
        ],
    )
    gold = GoldAnnotation(
        document_id="doc-1",
        entities=[GoldEntity(name="DMA", type=EntityType.MODULE, source_refs=[source_ref])],
    )
    ir_path = tmp_path / "hardware_spec.json"
    gold_path = tmp_path / "gold.json"
    output = tmp_path / "evaluation"
    ir_path.write_text(ir.model_dump_json(indent=2), encoding="utf-8")
    gold_path.write_text(gold.model_dump_json(indent=2), encoding="utf-8")

    result = runner.invoke(
        app,
        ["evaluate", str(ir_path), str(gold_path), "--output", str(output), "--run-id", "cli"],
    )

    assert result.exit_code == 0
    assert "overall_f1" in result.stdout
    assert (output / "evaluation_report.json").is_file()
    assert (output / "evaluation_report.md").is_file()
