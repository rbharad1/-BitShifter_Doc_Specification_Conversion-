from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from app.config import DEFAULT_CONFIG
from app.schemas import HardwareIR


class QualityValidationEngine:
    def analyze(self, hir: HardwareIR) -> dict[str, Any]:
        issues: list[dict[str, Any]] = []

        issues.extend(self._find_missing_modules(hir))
        issues.extend(self._find_duplicate_registers(hir))
        issues.extend(self._find_unknown_signals(hir))
        issues.extend(self._find_broken_dependencies(hir))

        severity_counts = Counter(issue["severity"] for issue in issues)
        confidence_score = self._confidence_score(issues)
        rerun_candidates = self._rerun_candidates(issues)

        return {
            "validation_version": "1.0.0",
            "status": "pass" if not issues else "warn",
            "confidence_score": confidence_score,
            "issue_count": len(issues),
            "severity_counts": dict(sorted(severity_counts.items(), key=lambda item: item[0])),
            "issues": issues,
            "rerun_candidates": rerun_candidates,
        }

    def _find_missing_modules(self, hir: HardwareIR) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        present = {entity.canonical_name for entity in hir.entities}
        object_ids_by_section: dict[str, list[str]] = defaultdict(list)
        for semantic_object in hir.objects:
            object_ids_by_section[semantic_object.section_id].append(semantic_object.id)
        for section in hir.structure:
            if section.level == 0:
                continue
            title = section.title.lower()
            for term in DEFAULT_CONFIG.hardware_terms:
                if term in title and term not in present:
                    issue_key = f"missing_module::{section.id}::{term}"
                    issues.append(
                        self._issue_payload(
                            issue_id=issue_key,
                            issue_type="missing_module",
                            severity="medium",
                            message=f"Section '{section.title}' suggests module '{term}' but no entity was extracted.",
                            affected_hir_paths=[
                                f"structure.section:{section.id}",
                                f"entities.canonical_name:{term}",
                            ],
                            candidate_object_ids=object_ids_by_section.get(section.id, [])[:12],
                            recommended_action="Re-run extraction for this section and refresh entity detection for the expected module.",
                            context={
                                "section_id": section.id,
                                "section_title": section.title,
                                "expected_module": term,
                            },
                        )
                    )
        return issues

    def _find_duplicate_registers(self, hir: HardwareIR) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for register in hir.register_entries:
            key = register.name.strip().lower()
            if not key:
                continue
            by_name[key].append(register.model_dump())

        for key, entries in sorted(by_name.items(), key=lambda item: item[0]):
            if len(entries) <= 1:
                continue
            object_ids: list[str] = []
            for entry in entries:
                provenance = entry.get("provenance", {}) if isinstance(entry.get("provenance"), dict) else {}
                for object_id in provenance.get("source_object_ids", []):
                    value = str(object_id)
                    if value and value not in object_ids:
                        object_ids.append(value)
            issues.append(
                self._issue_payload(
                    issue_id=f"duplicate_register::{key}",
                    issue_type="duplicate_register",
                    severity="high",
                    message=f"Register '{key}' appears {len(entries)} times.",
                    affected_hir_paths=[f"register_entries.name:{key}"],
                    candidate_object_ids=object_ids,
                    recommended_action="Re-parse candidate register rows and merge or split by address/offset consistency.",
                    context={
                        "register_name": key,
                        "occurrences": len(entries),
                        "entries": entries,
                    },
                )
            )
        return issues

    def _find_unknown_signals(self, hir: HardwareIR) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        for signal in hir.signal_entries:
            if signal.direction or signal.signal_type:
                continue
            signal_name = signal.name
            provenance_ids = signal.provenance.source_object_ids if signal.provenance else []
            issues.append(
                self._issue_payload(
                    issue_id=f"unknown_signal::{signal_name.lower()}",
                    issue_type="unknown_signal",
                    severity="medium",
                    message=f"Signal '{signal_name}' is missing direction/type metadata.",
                    affected_hir_paths=[f"signal_entries.name:{signal_name}"],
                    candidate_object_ids=[str(object_id) for object_id in provenance_ids],
                    recommended_action="Re-parse the signal table context and infer missing direction/type from headers and neighboring rows.",
                    context={
                        "signal_name": signal_name,
                        "description": signal.description,
                    },
                )
            )
        return issues

    def _find_broken_dependencies(self, hir: HardwareIR) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        entity_ids = {entity.id for entity in hir.entities}
        for relationship in hir.relationships:
            if relationship.source_entity_id in entity_ids and relationship.target_entity_id in entity_ids:
                continue
            issues.append(
                self._issue_payload(
                    issue_id=f"broken_dependency::{relationship.id}",
                    issue_type="broken_dependency",
                    severity="high",
                    message="Relationship references missing source or target entity.",
                    affected_hir_paths=[f"relationships.id:{relationship.id}"],
                    candidate_object_ids=[str(object_id) for object_id in relationship.source_object_ids],
                    recommended_action="Rebuild relationship edges after refreshing entity IDs and co-occurrence evidence.",
                    context={
                        "relationship_id": relationship.id,
                        "source_entity_id": relationship.source_entity_id,
                        "target_entity_id": relationship.target_entity_id,
                    },
                )
            )
        return issues

    @staticmethod
    def _confidence_score(issues: list[dict[str, Any]]) -> float:
        penalty_map = {
            "high": 0.14,
            "medium": 0.07,
            "low": 0.03,
        }
        score = 1.0
        for issue in issues:
            severity = str(issue.get("severity", "low")).lower()
            score -= penalty_map.get(severity, 0.03)
        return round(max(score, 0.0), 3)

    @staticmethod
    def _rerun_candidates(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
        candidates: dict[str, dict[str, Any]] = {}
        for issue in issues:
            issue_type = str(issue.get("issue_type", "unknown"))
            context = issue.get("context", {}) if isinstance(issue.get("context"), dict) else {}
            candidate_object_ids = [str(object_id) for object_id in issue.get("candidate_object_ids", []) if str(object_id)]
            affected_hir_paths = [str(path) for path in issue.get("affected_hir_paths", []) if str(path)]
            severity = str(issue.get("severity", "medium"))
            recommended_action = str(issue.get("recommended_action", ""))
            if issue_type == "missing_module":
                section_id = str(context.get("section_id", ""))
                if section_id:
                    candidates[section_id] = {
                        "candidate_id": f"candidate::{section_id}",
                        "target": section_id,
                        "reason": "missing module in section",
                        "issue_type": issue_type,
                        "severity": severity,
                        "affected_hir_paths": affected_hir_paths,
                        "candidate_object_ids": candidate_object_ids,
                        "recommended_action": recommended_action,
                    }
            elif issue_type == "duplicate_register":
                register_name = str(context.get("register_name", ""))
                if register_name:
                    key = f"register::{register_name}"
                    candidates[key] = {
                        "candidate_id": f"candidate::{key}",
                        "target": register_name,
                        "reason": "duplicate register resolution",
                        "issue_type": issue_type,
                        "severity": severity,
                        "affected_hir_paths": affected_hir_paths,
                        "candidate_object_ids": candidate_object_ids,
                        "recommended_action": recommended_action,
                    }
            elif issue_type == "unknown_signal":
                signal_name = str(context.get("signal_name", ""))
                if signal_name:
                    key = f"signal::{signal_name}"
                    candidates[key] = {
                        "candidate_id": f"candidate::{key}",
                        "target": signal_name,
                        "reason": "signal metadata completion",
                        "issue_type": issue_type,
                        "severity": severity,
                        "affected_hir_paths": affected_hir_paths,
                        "candidate_object_ids": candidate_object_ids,
                        "recommended_action": recommended_action,
                    }
            elif issue_type == "broken_dependency":
                relationship_id = str(context.get("relationship_id", ""))
                if relationship_id:
                    key = f"relationship::{relationship_id}"
                    candidates[key] = {
                        "candidate_id": f"candidate::{key}",
                        "target": relationship_id,
                        "reason": "relationship dependency repair",
                        "issue_type": issue_type,
                        "severity": severity,
                        "affected_hir_paths": affected_hir_paths,
                        "candidate_object_ids": candidate_object_ids,
                        "recommended_action": recommended_action,
                    }
        return [candidates[key] for key in sorted(candidates.keys())]

    @staticmethod
    def _issue_payload(
        issue_id: str,
        issue_type: str,
        severity: str,
        message: str,
        affected_hir_paths: list[str],
        candidate_object_ids: list[str],
        recommended_action: str,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "issue_id": issue_id,
            "issue_type": issue_type,
            "severity": severity,
            "message": message,
            "affected_hir_paths": sorted({path for path in affected_hir_paths if path}),
            "candidate_object_ids": sorted({object_id for object_id in candidate_object_ids if object_id}),
            "recommended_action": recommended_action,
            "context": context,
        }
