from __future__ import annotations

import re
from collections import defaultdict

from app.schemas import IndexedObjectRecord, ObjectIndexSnapshot, RetrievalHit, SemanticObject, StructureNode

_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+")
_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "are",
    "was",
    "were",
    "into",
    "uses",
    "use",
    "table",
    "section",
}


def _tokenize(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN_PATTERN.findall(text)]


class ObjectIndexer:
    def build(self, semantic_objects: list[SemanticObject], structure_nodes: list[StructureNode]) -> ObjectIndexSnapshot:
        parent_by_section_id = {node.id: node.parent_id for node in structure_nodes}
        section_to_object_ids: dict[str, list[str]] = defaultdict(list)
        records: list[IndexedObjectRecord] = []

        for semantic_object in semantic_objects:
            section_to_object_ids[semantic_object.section_id].append(semantic_object.id)
            records.append(
                IndexedObjectRecord(
                    object_id=semantic_object.id,
                    kind=semantic_object.kind.value,
                    page=semantic_object.page,
                    section_id=semantic_object.section_id,
                    section_path=list(semantic_object.section_path),
                    parent_section_id=parent_by_section_id.get(semantic_object.section_id),
                    content_preview=semantic_object.content[:160],
                    keywords=self._keywords_for_object(semantic_object),
                )
            )

        return ObjectIndexSnapshot(
            total_objects=len(records),
            records=records,
            section_to_object_ids=dict(section_to_object_ids),
        )

    @staticmethod
    def _keywords_for_object(semantic_object: SemanticObject) -> list[str]:
        tokens = _tokenize(f"{' '.join(semantic_object.section_path)} {semantic_object.content}")
        deduped: list[str] = []
        seen: set[str] = set()
        for token in tokens:
            if token in _STOPWORDS or len(token) < 2:
                continue
            if token in seen:
                continue
            deduped.append(token)
            seen.add(token)
            if len(deduped) >= 24:
                break
        return deduped


class DeterministicRetriever:
    def retrieve(
        self,
        object_index: ObjectIndexSnapshot,
        query: str,
        top_k: int = 8,
        kind_filter: list[str] | None = None,
        section_hint: str | None = None,
    ) -> list[RetrievalHit]:
        query_terms = [token for token in _tokenize(query) if token not in _STOPWORDS]
        if not query_terms:
            return []

        normalized_kind_filter = {kind.strip().lower() for kind in (kind_filter or []) if kind.strip()}
        normalized_section_hint = (section_hint or "").strip().lower()
        hits: list[RetrievalHit] = []

        for record in object_index.records:
            if normalized_kind_filter and record.kind.lower() not in normalized_kind_filter:
                continue

            keyword_set = set(record.keywords)
            matched_terms = sorted({term for term in query_terms if term in keyword_set})
            score = float(len(matched_terms) * 3)

            preview_lc = record.content_preview.lower()
            if any(term in preview_lc for term in query_terms):
                score += 1.5

            if normalized_section_hint and any(normalized_section_hint in part.lower() for part in record.section_path):
                score += 1.0

            if score <= 0:
                continue

            hits.append(
                RetrievalHit(
                    object_id=record.object_id,
                    kind=record.kind,
                    page=record.page,
                    section_id=record.section_id,
                    section_path=list(record.section_path),
                    score=score,
                    matched_terms=matched_terms,
                    snippet=record.content_preview,
                )
            )

        hits.sort(key=lambda item: (-item.score, item.page, item.object_id))
        return hits[: max(1, top_k)]
