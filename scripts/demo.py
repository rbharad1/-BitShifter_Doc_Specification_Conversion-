"""Run a local end-to-end demo compile and smoke evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path

from hardware_spec_compiler.config.settings import CompilerConfig
from hardware_spec_compiler.evaluation import GoldAnnotation, evaluate_ir, write_evaluation_reports
from hardware_spec_compiler.ir.serialization import read_ir
from hardware_spec_compiler.pipeline.compiler import HardwareSpecCompiler


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Hardware Specification Compiler demo.")
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("examples/demo_hardware_spec.txt"),
        help="Source specification to compile.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/demo"),
        help="Output root for compiler artifacts.",
    )
    parser.add_argument(
        "--evaluation-output",
        type=Path,
        default=Path("evaluation/demo"),
        help="Output directory for smoke evaluation artifacts.",
    )
    parser.add_argument(
        "--skip-evaluation",
        action="store_true",
        help="Compile only and skip the generated smoke gold evaluation.",
    )
    args = parser.parse_args()

    compiler = HardwareSpecCompiler(CompilerConfig(output_dir=args.output, _env_file=None))
    result = compiler.compile(args.source)
    hardware_spec_path = result.output_directory / "hardware_spec.json"
    print(f"run_id={result.run_id}")
    print(f"status={result.status.value}")
    print(f"output_directory={result.output_directory}")
    print(f"hardware_spec={hardware_spec_path}")
    print(f"structured_markdown={result.output_directory / 'structured_markdown.md'}")

    if args.skip_evaluation:
        return

    ir = read_ir(hardware_spec_path)
    smoke_gold = GoldAnnotation(
        document_id=ir.document.id,
        sections=[
            {"title": section.title, "level": section.level, "source_refs": section.source_refs}
            for section in ir.sections
        ],
    )
    report = evaluate_ir(ir, smoke_gold, run_id=result.run_id)
    write_evaluation_reports(report, args.evaluation_output)
    print(f"evaluation_report={args.evaluation_output / 'evaluation_report.json'}")


if __name__ == "__main__":
    main()
