"""Deterministic clock and reset extraction."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.extraction.deterministic import (
    Frequency,
    ResetSignal,
    parse_frequencies,
    parse_reset_signals,
)


class ClockCandidate(BaseModel):
    """Clock candidate with optional frequency."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    frequency: Frequency | None = None


def parse_clock_candidates(text: str) -> list[ClockCandidate]:
    """Parse clocks with nearby frequency values."""

    frequencies = parse_frequencies(text)
    candidates: list[ClockCandidate] = []
    for match in re.finditer(r"\b(?P<name>[A-Za-z_][A-Za-z0-9_]*clk[A-Za-z0-9_]*)\b", text):
        frequency = frequencies[0] if frequencies else None
        candidates.append(ClockCandidate(name=match.group("name"), frequency=frequency))
    return candidates


def parse_reset_candidates(text: str) -> list[ResetSignal]:
    """Parse reset candidates from signal names."""

    return parse_reset_signals(text)
