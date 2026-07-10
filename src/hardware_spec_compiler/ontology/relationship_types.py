"""Controlled hardware relationship ontology."""

from enum import StrEnum


class RelationshipType(StrEnum):
    """Allowed hardware relationship types."""

    CONTAINS = "contains"
    PART_OF = "part_of"
    CONNECTS_TO = "connects_to"
    USES_INTERFACE = "uses_interface"
    DEPENDS_ON = "depends_on"
    CLOCKED_BY = "clocked_by"
    RESET_BY = "reset_by"
    READS_FROM = "reads_from"
    WRITES_TO = "writes_to"
    TRANSFERS_TO = "transfers_to"
    SENDS_TO = "sends_to"
    RECEIVES_FROM = "receives_from"
    CONTROLS = "controls"
    RAISES = "raises"
    IMPLEMENTS = "implements"
    CONFIGURED_BY = "configured_by"
    MAPPED_TO = "mapped_to"
    TRANSITIONS_TO = "transitions_to"
    REQUIRES = "requires"


ARCHITECTURE_RELATIONSHIPS: frozenset[RelationshipType] = frozenset(
    {
        RelationshipType.CONTAINS,
        RelationshipType.PART_OF,
        RelationshipType.CONNECTS_TO,
        RelationshipType.USES_INTERFACE,
    }
)

DATA_FLOW_RELATIONSHIPS: frozenset[RelationshipType] = frozenset(
    {
        RelationshipType.READS_FROM,
        RelationshipType.WRITES_TO,
        RelationshipType.TRANSFERS_TO,
        RelationshipType.SENDS_TO,
        RelationshipType.RECEIVES_FROM,
    }
)

DEPENDENCY_RELATIONSHIPS: frozenset[RelationshipType] = frozenset(
    {
        RelationshipType.DEPENDS_ON,
        RelationshipType.CLOCKED_BY,
        RelationshipType.RESET_BY,
        RelationshipType.USES_INTERFACE,
        RelationshipType.CONFIGURED_BY,
        RelationshipType.REQUIRES,
    }
)
