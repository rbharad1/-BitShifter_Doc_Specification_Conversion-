"""Table normalization helpers."""

from hardware_spec_compiler.ingestion.models import Table, TableCell
from hardware_spec_compiler.normalization.text import normalize_text


def normalize_table(table: Table) -> Table:
    """Normalize table cell whitespace while preserving row/column structure."""

    return table.model_copy(
        update={
            "cells": [
                TableCell(
                    row_index=cell.row_index,
                    column_index=cell.column_index,
                    column_name=normalize_text(cell.column_name) if cell.column_name else None,
                    raw_text=cell.raw_text,
                    normalized_text=normalize_text(cell.raw_text),
                )
                for cell in table.cells
            ]
        }
    )
