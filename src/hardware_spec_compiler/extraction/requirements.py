"""Deterministic requirement and constraint extraction."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.ir.models import NormativeStrength


class RequirementCandidate(BaseModel):
    """Requirement sentence parsed from normative language."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    identifier: str | None = None
    text: str = Field(min_length=1)
    normative_strength: NormativeStrength


REQ_ID_PATTERN = re.compile(r"\bREQ-[A-Z0-9]+-\d+\b")
NORMATIVE_PATTERN = re.compile(r"\b(must|shall|should|may)\b", re.IGNORECASE)


def parse_requirement_candidates(text: str) -> list[RequirementCandidate]:
    """Parse requirement-like sentences containing normative language."""

    candidates: list[RequirementCandidate] = []
    for sentence in _sentences(text):
        normative = NORMATIVE_PATTERN.search(sentence)
        if normative is None:
            continue
        identifier = REQ_ID_PATTERN.search(sentence)
        candidates.append(
            RequirementCandidate(
                identifier=identifier.group(0) if identifier else None,
                text=sentence.strip(),
                normative_strength=NormativeStrength(normative.group(1).lower()),
            )
        )
    return candidates


def _sentences(text: str) -> list[str]:
    return [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", text) if sentence.strip()]
