from __future__ import annotations

from typing import Any


class RerunOrchestrator:
    def build_plan(self, quality_validation: dict[str, Any]) -> dict[str, Any]:
        rerun_candidates = quality_validation.get("rerun_candidates", [])
        plan_items: list[dict[str, Any]] = []

        for index, candidate in enumerate(rerun_candidates, start=1):
            issue_type = str(candidate.get("issue_type", "unknown"))
            target = str(candidate.get("target", ""))
            reason = str(candidate.get("reason", ""))
            candidate_id = str(candidate.get("candidate_id", f"candidate::{index}"))
            severity = str(candidate.get("severity", "medium"))
            affected_hir_paths = [str(path) for path in candidate.get("affected_hir_paths", []) if str(path)]
            candidate_object_ids = [str(object_id) for object_id in candidate.get("candidate_object_ids", []) if str(object_id)]
            recommended_action = str(candidate.get("recommended_action", ""))
            scope, strategy = self._strategy_for_issue(issue_type)
            plan_items.append(
                {
                    "step": index,
                    "candidate_id": candidate_id,
                    "scope": scope,
                    "target": target,
                    "issue_type": issue_type,
                    "severity": severity,
                    "reason": reason,
                    "affected_hir_paths": affected_hir_paths,
                    "candidate_object_ids": candidate_object_ids,
                    "recommended_action": recommended_action,
                    "strategy": strategy,
                    "status": "planned",
                }
            )

        return {
            "rerun_plan_version": "1.0.0",
            "status": "ready" if plan_items else "not_required",
            "plan_item_count": len(plan_items),
            "plan_items": plan_items,
        }

    @staticmethod
    def _strategy_for_issue(issue_type: str) -> tuple[str, str]:
        mapping = {
            "missing_module": (
                "section",
                "Re-run object extraction for the section and refresh entity detection with expanded context.",
            ),
            "duplicate_register": (
                "register",
                "Re-parse candidate register tables and resolve duplicate names by address/offset fields.",
            ),
            "unknown_signal": (
                "signal",
                "Re-parse signal table rows and infer direction/type using neighboring rows and headers.",
            ),
            "broken_dependency": (
                "relationship",
                "Rebuild relationship edges after refreshing entity ID map and co-occurrence evidence.",
            ),
        }
        return mapping.get(
            issue_type,
            ("general", "Re-run targeted extraction for this item with additional context windows."),
        )
