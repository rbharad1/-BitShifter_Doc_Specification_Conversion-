"""Export JSON Schemas for versioned compiler contracts."""

from pathlib import Path

from hardware_spec_compiler.ir.serialization import write_ir_schema

if __name__ == "__main__":
    write_ir_schema(Path("schemas/hardware_spec_ir.schema.json"))
