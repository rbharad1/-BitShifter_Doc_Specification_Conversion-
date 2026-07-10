"""Schema-level validation entry points."""

from hardware_spec_compiler.ir.models import HardwareSpecIR


def validate_ir_schema(ir: HardwareSpecIR) -> HardwareSpecIR:
    """Return the IR after Pydantic schema validation."""

    return HardwareSpecIR.model_validate(ir.model_dump())
