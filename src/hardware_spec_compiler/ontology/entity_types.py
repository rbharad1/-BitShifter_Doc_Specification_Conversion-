"""Controlled hardware entity ontology."""

from enum import StrEnum


class EntityType(StrEnum):
    """Allowed hardware entity types."""

    CHIP = "Chip"
    SUBSYSTEM = "Subsystem"
    MODULE = "Module"
    BLOCK = "Block"
    INTERFACE = "Interface"
    PORT = "Port"
    SIGNAL = "Signal"
    REGISTER = "Register"
    REGISTER_FIELD = "RegisterField"
    MEMORY = "Memory"
    MEMORY_REGION = "MemoryRegion"
    CLOCK = "Clock"
    RESET = "Reset"
    INTERRUPT = "Interrupt"
    PARAMETER = "Parameter"
    REQUIREMENT = "Requirement"
    CONSTRAINT = "Constraint"
    STATE_MACHINE = "StateMachine"
    STATE = "State"
    DOCUMENT_SECTION = "DocumentSection"
    UNKNOWN = "Unknown"
