"""Deterministic signal and interface validation rules."""

from __future__ import annotations

from hardware_spec_compiler.extraction.signals import SignalCandidate
from hardware_spec_compiler.ir.models import ValidationIssue, ValidationSeverity

VALID_DIRECTIONS = {"input", "output", "inout"}


def validate_signals(signals: list[SignalCandidate]) -> list[ValidationIssue]:
    """Validate signal width, direction, and duplicate/conflicting definitions."""

    issues: list[ValidationIssue] = []
    seen: dict[str, SignalCandidate] = {}
    for signal in signals:
        if signal.width <= 0:
            issues.append(
                _issue("SIGNAL_WIDTH_INVALID", f"Signal {signal.name} width must be positive")
            )
        if signal.direction is not None and signal.direction not in VALID_DIRECTIONS:
            issues.append(
                _issue("SIGNAL_DIRECTION_INVALID", f"Signal {signal.name} direction is invalid")
            )
        previous = seen.get(signal.name)
        if previous is not None:
            if previous.width != signal.width:
                issues.append(
                    _issue("SIGNAL_WIDTH_CONFLICT", f"Signal {signal.name} has conflicting widths")
                )
            if previous.direction != signal.direction:
                issues.append(
                    _issue(
                        "SIGNAL_DIRECTION_CONFLICT",
                        f"Signal {signal.name} has conflicting directions",
                    )
                )
        seen[signal.name] = signal
    return issues


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        id=f"issue-{code.lower()}",
        severity=ValidationSeverity.ERROR,
        code=code,
        message=message,
        suggested_action="Review signal definition and interface context.",
    )
