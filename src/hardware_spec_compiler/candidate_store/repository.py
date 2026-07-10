"""In-memory candidate repository for deterministic phase tests and orchestration."""

from collections.abc import Iterable
from typing import TypeVar

from hardware_spec_compiler.candidate_store.models import (
    CandidateConstraint,
    CandidateEntity,
    CandidateRelationship,
    CandidateRequirement,
    CandidateState,
)

CandidateT = TypeVar(
    "CandidateT",
    CandidateEntity,
    CandidateRelationship,
    CandidateRequirement,
    CandidateConstraint,
)


class CandidateRepository:
    """Store candidates separately from the committed Hardware Specification IR."""

    def __init__(self) -> None:
        self._entities: dict[str, CandidateEntity] = {}
        self._relationships: dict[str, CandidateRelationship] = {}
        self._requirements: dict[str, CandidateRequirement] = {}
        self._constraints: dict[str, CandidateConstraint] = {}

    def add_entity(self, candidate: CandidateEntity) -> None:
        """Add or replace a candidate entity by ID."""

        self._entities[candidate.id] = candidate

    def add_relationship(self, candidate: CandidateRelationship) -> None:
        """Add or replace a candidate relationship by ID."""

        self._relationships[candidate.id] = candidate

    def add_requirement(self, candidate: CandidateRequirement) -> None:
        """Add or replace a candidate requirement by ID."""

        self._requirements[candidate.id] = candidate

    def add_constraint(self, candidate: CandidateConstraint) -> None:
        """Add or replace a candidate constraint by ID."""

        self._constraints[candidate.id] = candidate

    def entities(self, state: CandidateState | None = None) -> list[CandidateEntity]:
        """Return entity candidates, optionally filtered by lifecycle state."""

        return self._filter(self._entities.values(), state)

    def relationships(self, state: CandidateState | None = None) -> list[CandidateRelationship]:
        """Return relationship candidates, optionally filtered by lifecycle state."""

        return self._filter(self._relationships.values(), state)

    def requirements(self, state: CandidateState | None = None) -> list[CandidateRequirement]:
        """Return requirement candidates, optionally filtered by lifecycle state."""

        return self._filter(self._requirements.values(), state)

    def constraints(self, state: CandidateState | None = None) -> list[CandidateConstraint]:
        """Return constraint candidates, optionally filtered by lifecycle state."""

        return self._filter(self._constraints.values(), state)

    def all_counts(self) -> dict[str, int]:
        """Return candidate counts by fact category."""

        return {
            "entities": len(self._entities),
            "relationships": len(self._relationships),
            "requirements": len(self._requirements),
            "constraints": len(self._constraints),
        }

    @staticmethod
    def _filter(candidates: Iterable[CandidateT], state: CandidateState | None) -> list[CandidateT]:
        if state is None:
            return list(candidates)
        return [candidate for candidate in candidates if candidate.state == state]
