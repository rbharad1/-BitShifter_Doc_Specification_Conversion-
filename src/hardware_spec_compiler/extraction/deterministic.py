"""Deterministic parsers for common hardware specification syntax."""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AccessType(StrEnum):
    """Approved register access types."""

    RO = "RO"
    RW = "RW"
    WO = "WO"
    W1C = "W1C"
    W1S = "W1S"
    RC = "RC"


class ParsedAddress(BaseModel):
    """Parsed hexadecimal address or offset."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    value: int = Field(ge=0)


class BitRange(BaseModel):
    """Inclusive bit range with normalized MSB and LSB."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    msb: int = Field(ge=0)
    lsb: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_order(self) -> BitRange:
        """Require MSB to be greater than or equal to LSB."""

        if self.msb < self.lsb:
            raise ValueError("bit range MSB must be greater than or equal to LSB")
        return self


class SignalWidth(BaseModel):
    """Parsed signal name and width."""

    model_config = ConfigDict(extra="forbid")
    signal_name: str = Field(min_length=1)
    bit_range: BitRange | None = None
    width: int = Field(ge=1)


class Frequency(BaseModel):
    """Parsed frequency with normalized hertz value."""

    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1)
    value: float = Field(gt=0)
    unit: str = Field(min_length=1)
    hz: float = Field(gt=0)


class ResetSignal(BaseModel):
    """Parsed reset signal and optional polarity."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    polarity: str | None = None


ADDRESS_PATTERN = re.compile(r"0x[0-9A-Fa-f](?:_?[0-9A-Fa-f])*")
BRACKET_BIT_RANGE_PATTERN = re.compile(r"\[(?P<msb>\d+)(?::(?P<lsb>\d+))?\]")
PROSE_BIT_RANGE_PATTERN = re.compile(
    r"\bbits?\s+(?P<msb>\d+)\s+(?:through|to|:)\s+(?P<lsb>\d+)\b",
    re.IGNORECASE,
)
SIGNAL_WIDTH_PATTERN = re.compile(
    r"\b(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\[(?P<msb>\d+):(?P<lsb>\d+)\]"
)
FREQUENCY_PATTERN = re.compile(
    r"\b(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>Hz|kHz|MHz|GHz)\b",
    re.IGNORECASE,
)
RESET_NAME_PATTERN = re.compile(
    r"\b(?P<name>[A-Za-z_][A-Za-z0-9_]*(?:_n|_N|nreset|reset_n|RESET_N))\b"
)

FREQUENCY_MULTIPLIERS: dict[str, float] = {
    "hz": 1.0,
    "khz": 1_000.0,
    "mhz": 1_000_000.0,
    "ghz": 1_000_000_000.0,
}


def parse_addresses(text: str) -> list[ParsedAddress]:
    """Parse hexadecimal addresses, accepting underscore separators."""

    return [
        ParsedAddress(text=match.group(0), value=int(match.group(0).replace("_", ""), 16))
        for match in ADDRESS_PATTERN.finditer(text)
    ]


def parse_bit_ranges(text: str) -> list[BitRange]:
    """Parse bracketed and prose bit ranges."""

    ranges: list[BitRange] = []
    for match in BRACKET_BIT_RANGE_PATTERN.finditer(text):
        msb = int(match.group("msb"))
        lsb = int(match.group("lsb") or match.group("msb"))
        ranges.append(BitRange(text=match.group(0), msb=msb, lsb=lsb))
    for match in PROSE_BIT_RANGE_PATTERN.finditer(text):
        ranges.append(
            BitRange(text=match.group(0), msb=int(match.group("msb")), lsb=int(match.group("lsb")))
        )
    return ranges


def parse_signal_widths(text: str) -> list[SignalWidth]:
    """Parse signal declarations with packed bit ranges such as AWADDR[39:0]."""

    widths: list[SignalWidth] = []
    for match in SIGNAL_WIDTH_PATTERN.finditer(text):
        bit_range = BitRange(
            text=f"[{match.group('msb')}:{match.group('lsb')}]",
            msb=int(match.group("msb")),
            lsb=int(match.group("lsb")),
        )
        widths.append(
            SignalWidth(
                signal_name=match.group("name"),
                bit_range=bit_range,
                width=bit_range.msb - bit_range.lsb + 1,
            )
        )
    return widths


def parse_frequencies(text: str) -> list[Frequency]:
    """Parse frequency values and normalize them to hertz."""

    frequencies: list[Frequency] = []
    for match in FREQUENCY_PATTERN.finditer(text):
        value = float(match.group("value"))
        unit = match.group("unit")
        frequencies.append(
            Frequency(
                text=match.group(0),
                value=value,
                unit=unit,
                hz=value * FREQUENCY_MULTIPLIERS[unit.lower()],
            )
        )
    return frequencies


def parse_access_type(text: str) -> AccessType | None:
    """Parse an approved register access type token."""

    token = text.strip().upper()
    return AccessType(token) if token in AccessType.__members__.values() else None


def parse_reset_signals(text: str) -> list[ResetSignal]:
    """Parse reset signal names and infer active-low naming when present."""

    resets: list[ResetSignal] = []
    for match in RESET_NAME_PATTERN.finditer(text):
        name = match.group("name")
        polarity = (
            "active_low" if name.endswith(("_n", "_N")) or name.upper() == "RESET_N" else None
        )
        resets.append(ResetSignal(name=name, polarity=polarity))
    return resets
