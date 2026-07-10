"""Deterministic cross-section entity resolution."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.candidate_store.models import CandidateEntity


class ResolvedEntity(BaseModel):
    """Canonical entity grouping produced by deterministic resolution."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    canonical_id: str = Field(min_length=1)
    canonical_name: str = Field(min_length=1)
    candidate_ids: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)


class EntityResolver:
    """Resolve aliases only when deterministic evidence supports the merge."""

    def resolve(self, candidates: list[CandidateEntity]) -> list[ResolvedEntity]:
        """Group candidate entities by type and deterministic alias/name evidence."""

        groups: list[list[CandidateEntity]] = []
        for candidate in candidates:
            match = next((group for group in groups if _can_merge(group[0], candidate)), None)
            if match is None:
                groups.append([candidate])
            else:
                match.append(candidate)
        return [_resolved_entity(group) for group in groups]


def _can_merge(left: CandidateEntity, right: CandidateEntity) -> bool:
    if left.entity_type != right.entity_type:
        return False
    left_names = _name_set(left)
    right_names = _name_set(right)
    return bool(left_names & right_names)


def _name_set(candidate: CandidateEntity) -> set[str]:
    names = {candidate.name, *candidate.aliases}
    normalized = {_normalize_name(name) for name in names if name}
    normalized.update(_acronym(name) for name in names if _acronym(name))
    return normalized


def _resolved_entity(group: list[CandidateEntity]) -> ResolvedEntity:
    canonical = max(group, key=lambda candidate: (candidate.confidence, len(candidate.name)))
    aliases = sorted(
        {alias for candidate in group for alias in [candidate.name, *candidate.aliases]}
    )
    return ResolvedEntity(
        canonical_id=canonical.id,
        canonical_name=canonical.name,
        candidate_ids=[candidate.id for candidate in group],
        aliases=aliases,
    )


def _normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.casefold())


def _acronym(name: str) -> str:
    words = re.findall(r"[A-Za-z][a-z]+|[A-Z]+(?=[A-Z]|$)", name.replace("_", " "))
    if len(words) < 2:
        return ""
    return "".join(word[0] for word in words).casefold()
