"""Deterministic register table extraction."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.extraction.deterministic import (
    AccessType,
    BitRange,
    ParsedAddress,
    parse_access_type,
    parse_addresses,
    parse_bit_ranges,
)
from hardware_spec_compiler.ingestion.models import SourceLocation, Table, TableCell


class RegisterFieldCandidate(BaseModel):
    """Deterministically parsed register field."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    name: str = Field(min_length=1)
    bit_range: BitRange | None = None
    access: AccessType | None = None
    reset_value: str | None = None
    description: str | None = None
    source_location: SourceLocation


class RegisterCandidate(BaseModel):
    """Deterministically parsed register and fields."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    name: str = Field(min_length=1)
    offset: ParsedAddress | None = None
    width: int | None = Field(default=None, gt=0)
    description: str | None = None
    fields: list[RegisterFieldCandidate] = Field(default_factory=list)
    source_location: SourceLocation


REGISTER_NAME_COLUMNS = {"register", "register name", "reg", "name"}
FIELD_NAME_COLUMNS = {"field", "field name", "bit field"}
OFFSET_COLUMNS = {"offset", "address", "addr"}
BITS_COLUMNS = {"bits", "bit", "bit range"}
ACCESS_COLUMNS = {"access", "type"}
RESET_COLUMNS = {"reset", "reset value", "default"}
DESCRIPTION_COLUMNS = {"description", "desc"}
WIDTH_COLUMNS = {"width", "size"}


def parse_register_table(table: Table) -> list[RegisterCandidate]:
    """Parse register candidates from a normalized table with recognizable columns."""

    rows = _rows(table.cells)
    registers: list[RegisterCandidate] = []
    by_name: dict[str, RegisterCandidate] = {}
    for row_index, cells in rows.items():
        if row_index == 0:
            continue
        values = {_column_key(cell): cell.normalized_text.strip() for cell in cells}
        register_name = _first_value(values, REGISTER_NAME_COLUMNS)
        field_name = _first_value(values, FIELD_NAME_COLUMNS)
        if not register_name and not field_name:
            continue
        if register_name:
            register = by_name.get(register_name)
            if register is None:
                register = RegisterCandidate(
                    name=register_name,
                    offset=_first_address(_first_value(values, OFFSET_COLUMNS)),
                    width=_first_int(_first_value(values, WIDTH_COLUMNS)),
                    description=_first_value(values, DESCRIPTION_COLUMNS) or None,
                    source_location=table.location.model_copy(update={"row_index": row_index}),
                )
                registers.append(register)
                by_name[register_name] = register
        else:
            register = registers[-1] if registers else None
        if register is not None and field_name:
            register.fields.append(
                RegisterFieldCandidate(
                    name=field_name,
                    bit_range=_first_bit_range(_first_value(values, BITS_COLUMNS)),
                    access=_first_access(_first_value(values, ACCESS_COLUMNS)),
                    reset_value=_first_value(values, RESET_COLUMNS) or None,
                    description=_first_value(values, DESCRIPTION_COLUMNS) or None,
                    source_location=table.location.model_copy(update={"row_index": row_index}),
                )
            )
    return registers


def _rows(cells: list[TableCell]) -> dict[int, list[TableCell]]:
    rows: dict[int, list[TableCell]] = {}
    for cell in cells:
        rows.setdefault(cell.row_index, []).append(cell)
    return {
        row_index: sorted(row, key=lambda cell: cell.column_index)
        for row_index, row in rows.items()
    }


def _column_key(cell: TableCell) -> str:
    return (cell.column_name or cell.normalized_text).strip().lower()


def _first_value(values: dict[str, str], columns: set[str]) -> str:
    for column in columns:
        value = values.get(column)
        if value:
            return value
    return ""


def _first_address(text: str) -> ParsedAddress | None:
    addresses = parse_addresses(text)
    return addresses[0] if addresses else None


def _first_bit_range(text: str) -> BitRange | None:
    ranges = parse_bit_ranges(text)
    return ranges[0] if ranges else None


def _first_access(text: str) -> AccessType | None:
    return parse_access_type(text) if text else None


def _first_int(text: str) -> int | None:
    return int(text) if text.isdigit() else None
