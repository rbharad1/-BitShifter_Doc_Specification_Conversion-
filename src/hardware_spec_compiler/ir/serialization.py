"""Serialization helpers for Hardware Specification IR."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hardware_spec_compiler.ir.models import HardwareSpecIR


def write_ir(ir: HardwareSpecIR, path: Path) -> None:
    """Write a canonical IR document as stable JSON."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ir.model_dump_json(indent=2), encoding="utf-8")


def read_ir(path: Path) -> HardwareSpecIR:
    """Read and validate a canonical IR document."""

    return HardwareSpecIR.model_validate_json(path.read_text(encoding="utf-8"))


def ir_json_schema() -> dict[str, Any]:
    """Return the JSON Schema for the canonical IR."""

    return HardwareSpecIR.model_json_schema()


def write_ir_schema(path: Path) -> None:
    """Write the canonical IR JSON Schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ir_json_schema(), indent=2, sort_keys=True), encoding="utf-8")
