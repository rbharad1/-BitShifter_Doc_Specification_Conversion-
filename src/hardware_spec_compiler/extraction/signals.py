"""Deterministic signal extraction."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.extraction.deterministic import SignalWidth, parse_signal_widths


class SignalCandidate(BaseModel):
    """Signal candidate parsed from deterministic syntax."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    width: int = Field(ge=1)
    direction: str | None = None


def parse_signal_candidates(text: str) -> list[SignalCandidate]:
    """Parse signal candidates from declarations such as `input AWADDR[39:0]`."""

    candidates: list[SignalCandidate] = []
    widths = parse_signal_widths(text)
    for width in widths:
        candidates.append(
            SignalCandidate(
                name=width.signal_name,
                width=width.width,
                direction=_direction_before(text, width),
            )
        )
    return candidates


def _direction_before(text: str, width: SignalWidth) -> str | None:
    index = text.find(width.signal_name)
    prefix = text[max(0, index - 32) : index].lower() if index >= 0 else ""
    for direction in ("input", "output", "inout"):
        if direction in prefix.split():
            return direction
    return None
