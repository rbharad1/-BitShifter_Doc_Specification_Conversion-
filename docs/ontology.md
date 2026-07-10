# Hardware Ontology

## Entity Types

Allowed entity types are:

- Chip
- Subsystem
- Module
- Block
- Interface
- Port
- Signal
- Register
- RegisterField
- Memory
- MemoryRegion
- Clock
- Reset
- Interrupt
- Parameter
- Requirement
- Constraint
- StateMachine
- State
- DocumentSection
- Unknown

Unknown concepts must use `Unknown` and be marked for human review.

## Relationship Types

Allowed relationship types are:

- contains
- part_of
- connects_to
- uses_interface
- depends_on
- clocked_by
- reset_by
- reads_from
- writes_to
- transfers_to
- sends_to
- receives_from
- controls
- raises
- implements
- configured_by
- mapped_to
- transitions_to
- requires

No extraction component may introduce relationship types outside this list.

## Verification Statuses

- VERIFIED
- INSUFFICIENT_EVIDENCE
- CONFLICTING_EVIDENCE
- UNRESOLVED_REFERENCE
- VALIDATION_FAILED

## Candidate Lifecycle

- PROPOSED
- SCHEMA_VALID
- VALIDATION_FAILED
- VERIFICATION_REQUIRED
- VERIFIED
- REJECTED
- CONFLICTED
- UNRESOLVED
- SUPERSEDED
