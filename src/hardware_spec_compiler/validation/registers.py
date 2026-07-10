"""Deterministic register validation rules."""

from __future__ import annotations

from hardware_spec_compiler.extraction.deterministic import AccessType
from hardware_spec_compiler.extraction.registers import RegisterCandidate
from hardware_spec_compiler.ir.models import ValidationIssue, ValidationSeverity


def validate_registers(registers: list[RegisterCandidate]) -> list[ValidationIssue]:
    """Validate register widths, field ranges, overlaps, offsets, and access types."""

    issues: list[ValidationIssue] = []
    seen_offsets: dict[int, str] = {}
    seen_names: set[str] = set()
    for register in registers:
        width = register.width or 32
        if width <= 0:
            issues.append(
                _issue("REGISTER_WIDTH_INVALID", f"Register {register.name} width must be positive")
            )
        if register.name in seen_names:
            issues.append(
                _issue("REGISTER_NAME_DUPLICATE", f"Duplicate register name {register.name}")
            )
        seen_names.add(register.name)
        if register.offset is not None:
            previous = seen_offsets.get(register.offset.value)
            if previous is not None and previous != register.name:
                issues.append(
                    _issue(
                        "REGISTER_OFFSET_DUPLICATE",
                        (
                            f"Registers {previous} and {register.name} "
                            f"share offset {register.offset.text}"
                        ),
                    )
                )
            seen_offsets[register.offset.value] = register.name
        used_bits: set[int] = set()
        for field in register.fields:
            if field.access is not None and field.access not in set(AccessType):
                issues.append(
                    _issue("REGISTER_ACCESS_INVALID", f"Invalid access type on {field.name}")
                )
            if field.bit_range is None:
                continue
            if field.bit_range.msb >= width:
                issues.append(
                    _issue(
                        "REGISTER_FIELD_RANGE_EXCEEDS_WIDTH",
                        f"Field {field.name} exceeds register {register.name} width {width}",
                    )
                )
            bits = set(range(field.bit_range.lsb, field.bit_range.msb + 1))
            if used_bits & bits:
                issues.append(
                    _issue(
                        "REGISTER_FIELD_OVERLAP",
                        f"Field {field.name} overlaps another field in register {register.name}",
                    )
                )
            used_bits.update(bits)
    return issues


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        id=f"issue-{code.lower()}",
        severity=ValidationSeverity.ERROR,
        code=code,
        message=message,
        suggested_action="Review register definition and source evidence.",
    )
