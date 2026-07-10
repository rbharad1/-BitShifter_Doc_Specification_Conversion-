from hardware_spec_compiler.extraction.deterministic import AccessType
from hardware_spec_compiler.extraction.registers import parse_register_table
from hardware_spec_compiler.ingestion.models import SourceLocation, Table, TableCell


def test_parse_register_table_extracts_registers_and_fields() -> None:
    table = Table(
        id="register-table",
        location=SourceLocation(document_id="doc-1", table_id="register-table"),
        order_index=0,
        cells=[
            _cell(0, 0, None, "Register"),
            _cell(0, 1, None, "Offset"),
            _cell(0, 2, None, "Field"),
            _cell(0, 3, None, "Bits"),
            _cell(0, 4, None, "Access"),
            _cell(0, 5, None, "Reset"),
            _cell(1, 0, "Register", "CTRL"),
            _cell(1, 1, "Offset", "0x1000"),
            _cell(1, 2, "Field", "ENABLE"),
            _cell(1, 3, "Bits", "[0]"),
            _cell(1, 4, "Access", "RW"),
            _cell(1, 5, "Reset", "0x0"),
            _cell(2, 0, "Register", "CTRL"),
            _cell(2, 1, "Offset", "0x1000"),
            _cell(2, 2, "Field", "DONE"),
            _cell(2, 3, "Bits", "[1]"),
            _cell(2, 4, "Access", "RO"),
            _cell(2, 5, "Reset", "0x0"),
        ],
    )

    registers = parse_register_table(table)

    assert len(registers) == 1
    assert registers[0].name == "CTRL"
    assert registers[0].offset is not None
    assert registers[0].offset.value == 0x1000
    assert [field.name for field in registers[0].fields] == ["ENABLE", "DONE"]
    assert registers[0].fields[0].access == AccessType.RW
    assert registers[0].fields[1].bit_range is not None
    assert registers[0].fields[1].bit_range.msb == 1


def _cell(row: int, column: int, column_name: str | None, text: str) -> TableCell:
    return TableCell(
        row_index=row,
        column_index=column,
        column_name=column_name,
        raw_text=text,
        normalized_text=text,
    )
