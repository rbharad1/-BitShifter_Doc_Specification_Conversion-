from __future__ import annotations

import re
from typing import Any


_TIME_UNIT_FACTORS_TO_NS: dict[str, float] = {
    "s": 1_000_000_000.0,
    "ms": 1_000_000.0,
    "us": 1_000.0,
    "ns": 1.0,
    "ps": 0.001,
}


def normalize_hex(value: str | None) -> str | None:
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None
    match = re.search(r"0x([0-9a-fA-F]+)", raw)
    if not match:
        return raw
    digits = match.group(1).upper()
    return f"0x{digits}"


def normalize_signal_direction(value: str | None) -> str | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    mapping = {
        "in": "input",
        "i": "input",
        "input": "input",
        "out": "output",
        "o": "output",
        "output": "output",
        "inout": "inout",
        "io": "inout",
    }
    return mapping.get(lowered, lowered or None)


def parse_numeric(value: str | None) -> float | None:
    if value is None:
        return None
    match = re.search(r"[-+]?\d*\.?\d+", value.strip())
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def normalize_timing_value(value: str | None, units_hint: str | None) -> dict[str, Any]:
    numeric = parse_numeric(value)
    if numeric is None:
        return {
            "raw": value,
            "value": value,
            "value_ns": None,
            "normalized_units": units_hint,
        }

    normalized_units = (units_hint or "").strip().lower()
    factor = _TIME_UNIT_FACTORS_TO_NS.get(normalized_units)
    value_ns = round(numeric * factor, 6) if factor is not None else None
    return {
        "raw": value,
        "value": numeric,
        "value_ns": value_ns,
        "normalized_units": normalized_units or None,
    }


def normalize_access(value: str | None) -> str | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    mapping = {
        "ro": "RO",
        "r/o": "RO",
        "rw": "RW",
        "r/w": "RW",
        "wo": "WO",
        "w/o": "WO",
    }
    return mapping.get(lowered, value.strip() or None)
