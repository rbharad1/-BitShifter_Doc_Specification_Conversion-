"""Deterministic clock and reset validation rules."""

from __future__ import annotations

from hardware_spec_compiler.extraction.clocks import ClockCandidate
from hardware_spec_compiler.extraction.deterministic import ResetSignal
from hardware_spec_compiler.ir.models import ValidationIssue, ValidationSeverity


def validate_clocks_resets(
    clocks: list[ClockCandidate], resets: list[ResetSignal]
) -> list[ValidationIssue]:
    """Validate clock frequencies and reset polarity conflicts."""

    issues: list[ValidationIssue] = []
    clock_hz: dict[str, float] = {}
    for clock in clocks:
        if clock.frequency is None:
            continue
        previous_hz = clock_hz.get(clock.name)
        if previous_hz is not None and previous_hz != clock.frequency.hz:
            issues.append(
                _issue(
                    "CLOCK_FREQUENCY_CONFLICT",
                    f"Clock {clock.name} has conflicting frequencies",
                )
            )
        clock_hz[clock.name] = clock.frequency.hz
    reset_polarity: dict[str, str | None] = {}
    for reset in resets:
        previous_polarity = reset_polarity.get(reset.name)
        if reset.name in reset_polarity and previous_polarity != reset.polarity:
            issues.append(
                _issue(
                    "RESET_POLARITY_CONFLICT",
                    f"Reset {reset.name} has conflicting polarity",
                )
            )
        reset_polarity[reset.name] = reset.polarity
    return issues


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        id=f"issue-{code.lower()}",
        severity=ValidationSeverity.ERROR,
        code=code,
        message=message,
        suggested_action="Review clock/reset definitions and source evidence.",
    )
