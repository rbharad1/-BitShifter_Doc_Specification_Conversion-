from __future__ import annotations

import re
from collections import defaultdict

from app.config import DEFAULT_CONFIG
from app.schemas import HardwareEntity, HardwareRelationship, SemanticObject


class EntityDetector:
    _TERM_TYPE_OVERRIDES: dict[str, str] = {
        "clock": "clock",
        "pll": "clock",
        "reset": "reset",
        "dma": "controller",
        "cpu": "controller",
        "cache": "memory",
        "ddr": "memory",
        "memory map": "memory",
        "interrupt": "interrupt",
        "axi": "interface",
        "apb": "interface",
        "ahb": "interface",
        "pcie": "interface",
        "spi": "interface",
        "uart": "interface",
        "gpio": "interface",
        "register": "register",
        "signal": "signal",
        "timing": "timing",
    }

    _RELATION_PATTERNS: list[tuple[str, str]] = [
        (r"\buses\b|\busing\b|\buse\b", "uses"),
        (r"\bcontrols\b|\bcontrol\b", "controls"),
        (r"\bconnected to\b|\bconnects to\b", "connects_to"),
        (r"\bdepends on\b|\bdependent on\b", "depends_on"),
        (r"\bclocked by\b|\bclock\b", "clock"),
        (r"\breset by\b|\breset\b", "reset"),
    ]

    def detect(self, semantic_objects: list[SemanticObject]) -> tuple[list[HardwareEntity], list[HardwareRelationship]]:
        entity_mentions: dict[str, dict[str, object]] = {}
        object_to_terms: dict[str, set[str]] = defaultdict(set)

        for semantic_object in semantic_objects:
            text = semantic_object.content.lower()
            if not text:
                continue
            for term in DEFAULT_CONFIG.hardware_terms:
                if not self._term_present(text, term):
                    continue
                canonical = term.strip().lower()
                entity_id = f"ent_{self._safe_id(canonical)}"
                mention = entity_mentions.setdefault(
                    canonical,
                    {
                        "id": entity_id,
                        "name": canonical.upper() if canonical.isalpha() and len(canonical) <= 5 else canonical.title(),
                        "canonical_name": canonical,
                        "entity_type": self._TERM_TYPE_OVERRIDES.get(canonical, "component"),
                        "aliases": set(),
                        "mentions": 0,
                        "source_object_ids": set(),
                    },
                )
                mention["mentions"] = int(mention["mentions"]) + 1
                cast_source_ids = mention["source_object_ids"]
                if isinstance(cast_source_ids, set):
                    cast_source_ids.add(semantic_object.id)
                object_to_terms[semantic_object.id].add(canonical)

        entities: list[HardwareEntity] = []
        for canonical, mention in sorted(entity_mentions.items(), key=lambda item: item[0]):
            mentions = int(mention["mentions"])
            confidence = min(0.6 + 0.08 * mentions, 0.98)
            entities.append(
                HardwareEntity(
                    id=str(mention["id"]),
                    name=str(mention["name"]),
                    canonical_name=str(mention["canonical_name"]),
                    entity_type=str(mention["entity_type"]),
                    aliases=sorted(list(mention["aliases"])) if isinstance(mention["aliases"], set) else [],
                    confidence=round(confidence, 3),
                    mentions=mentions,
                    source_object_ids=sorted(list(mention["source_object_ids"])) if isinstance(mention["source_object_ids"], set) else [],
                )
            )

        relationships = self._infer_relationships(semantic_objects, object_to_terms, entities)
        return entities, relationships

    def _infer_relationships(
        self,
        semantic_objects: list[SemanticObject],
        object_to_terms: dict[str, set[str]],
        entities: list[HardwareEntity],
    ) -> list[HardwareRelationship]:
        canonical_to_id = {entity.canonical_name: entity.id for entity in entities}
        relation_index: dict[tuple[str, str, str], set[str]] = defaultdict(set)

        object_lookup = {semantic_object.id: semantic_object for semantic_object in semantic_objects}
        for object_id, terms in object_to_terms.items():
            if len(terms) < 2:
                continue
            semantic_object = object_lookup.get(object_id)
            if semantic_object is None:
                continue
            relation_type = self._relation_from_text(semantic_object.content.lower())
            sorted_terms = sorted(terms)
            for source_term in sorted_terms:
                for target_term in sorted_terms:
                    if source_term == target_term:
                        continue
                    source_id = canonical_to_id.get(source_term)
                    target_id = canonical_to_id.get(target_term)
                    if not source_id or not target_id:
                        continue
                    relation_index[(source_id, target_id, relation_type)].add(object_id)

        relationships: list[HardwareRelationship] = []
        for relation_number, ((source_id, target_id, relation_type), source_objects) in enumerate(
            sorted(relation_index.items(), key=lambda item: (item[0][0], item[0][1], item[0][2])),
            start=1,
        ):
            relationships.append(
                HardwareRelationship(
                    id=f"rel_{relation_number}",
                    source_entity_id=source_id,
                    target_entity_id=target_id,
                    relation_type=relation_type,
                    confidence=round(min(0.55 + 0.1 * len(source_objects), 0.95), 3),
                    source_object_ids=sorted(source_objects),
                )
            )
        return relationships

    @classmethod
    def _relation_from_text(cls, text: str) -> str:
        for pattern, relation in cls._RELATION_PATTERNS:
            if re.search(pattern, text):
                return relation
        return "related_to"

    @staticmethod
    def _term_present(text: str, term: str) -> bool:
        escaped = re.escape(term)
        if " " in term:
            return bool(re.search(escaped, text))
        return bool(re.search(rf"\b{escaped}\b", text))

    @staticmethod
    def _safe_id(raw: str) -> str:
        cleaned = "".join(ch if ch.isalnum() else "_" for ch in raw)
        return cleaned.strip("_") or "entity"
