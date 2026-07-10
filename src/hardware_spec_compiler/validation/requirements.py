"""Deterministic requirement validation rules."""

from __future__ import annotations

from hardware_spec_compiler.extraction.requirements import RequirementCandidate
from hardware_spec_compiler.ir.models import NormativeStrength, ValidationIssue, ValidationSeverity


def validate_requirements(requirements: list[RequirementCandidate]) -> list[ValidationIssue]:
    """Validate requirement IDs, text, and normative strength."""

    issues: list[ValidationIssue] = []
    seen_ids: set[str] = set()
    for requirement in requirements:
        if not requirement.text.strip():
            issues.append(_issue("REQUIREMENT_TEXT_EMPTY", "Requirement text must be non-empty"))
        if requirement.normative_strength not in set(NormativeStrength):
            issues.append(
                _issue("REQUIREMENT_NORMATIVE_INVALID", "Requirement normative strength is invalid")
            )
        if requirement.identifier is not None:
            if requirement.identifier in seen_ids:
                issues.append(
                    _issue(
                        "REQUIREMENT_ID_DUPLICATE",
                        f"Duplicate requirement ID {requirement.identifier}",
                    )
                )
            seen_ids.add(requirement.identifier)
    return issues


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        id=f"issue-{code.lower()}",
        severity=ValidationSeverity.ERROR,
        code=code,
        message=message,
        suggested_action="Review requirement text and identifiers.",
    )
