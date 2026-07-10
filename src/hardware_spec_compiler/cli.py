"""Typer command-line interface."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from hardware_spec_compiler import CompilerConfig, HardwareSpecCompiler
from hardware_spec_compiler.evaluation import (
    GoldAnnotation,
    compare_reports,
    evaluate_ir,
    read_evaluation_report,
    write_evaluation_reports,
    write_regression_comparison,
)
from hardware_spec_compiler.ir.serialization import read_ir, write_ir_schema
from hardware_spec_compiler.orchestration.state import CompilationStatus
from hardware_spec_compiler.pipeline.run_index import RunIndex

app = typer.Typer(help="Hardware Specification Compiler")


@app.command()
def compile(
    input_path: Path,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("output"),
) -> None:
    """Create a compilation run for a source document."""

    compiler = HardwareSpecCompiler(CompilerConfig(output_dir=output))
    result = compiler.compile(input_path)
    typer.echo(result.model_dump_json(indent=2))
    if result.status == CompilationStatus.FAILED:
        raise typer.Exit(code=1)


@app.command()
def validate(ir_path: Path) -> None:
    """Validate a Hardware Specification IR JSON file against the canonical schema."""

    ir = read_ir(ir_path)
    typer.echo(f"valid schema_version={ir.schema_version}")


@app.command()
def schemas(
    output: Annotated[Path, typer.Option()] = Path("schemas/hardware_spec_ir.schema.json"),
) -> None:
    """Export the canonical IR JSON Schema."""

    write_ir_schema(output)
    typer.echo(str(output))


@app.command("runs")
def list_runs(output: Annotated[Path, typer.Option("--output", "-o")] = Path("output")) -> None:
    """List indexed compiler runs."""

    records = [record.model_dump(mode="json") for record in RunIndex(output).list_runs()]
    typer.echo(json.dumps(records, indent=2))


@app.command("show")
def show_run(
    run_id: str,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("output"),
) -> None:
    """Show metadata for one indexed compiler run."""

    record = RunIndex(output).get_run(run_id)
    if record is None:
        typer.echo(f"Run not found: {run_id}", err=True)
        raise typer.Exit(code=1)
    typer.echo(json.dumps(record.model_dump(mode="json"), indent=2))


@app.command("artifact")
def artifact_path(
    run_id: str,
    artifact: str,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("output"),
) -> None:
    """Print the local path for a generated artifact."""

    path = RunIndex(output).artifact_path(run_id, artifact)
    if path is None:
        typer.echo(f"Artifact not found: {artifact}", err=True)
        raise typer.Exit(code=1)
    typer.echo(str(path))


@app.command("evaluate")
def evaluate(
    ir_path: Path,
    gold_path: Path,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("evaluation"),
    run_id: Annotated[str, typer.Option("--run-id")] = "manual",
    baseline: Annotated[Path | None, typer.Option("--baseline")] = None,
) -> None:
    """Evaluate an IR JSON file against gold annotations."""

    ir = read_ir(ir_path)
    gold = GoldAnnotation.model_validate_json(gold_path.read_text(encoding="utf-8"))
    report = evaluate_ir(ir, gold, run_id=run_id)
    write_evaluation_reports(report, output)
    response: dict[str, object] = {
        "report": str(output / "evaluation_report.json"),
        "markdown": str(output / "evaluation_report.md"),
        "overall_f1": report.overall_f1,
    }
    if baseline is not None:
        comparison = compare_reports(report, read_evaluation_report(baseline))
        write_regression_comparison(comparison, output)
        response["regressed_components"] = comparison.regressed_components
        response["regression_comparison"] = str(output / "regression_comparison.json")
    typer.echo(json.dumps(response, indent=2))
