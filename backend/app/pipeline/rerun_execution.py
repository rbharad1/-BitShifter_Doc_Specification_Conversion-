from __future__ import annotations

from typing import Any

from app.schemas import CompilationResult


class RerunExecutionPreviewEngine:
    def preview(self, result: CompilationResult, rerun_plan: dict[str, Any]) -> dict[str, Any]:
        plan_items = rerun_plan.get("plan_items", [])
        structure_lookup = {node.id: node for node in result.hir.structure}
        object_lookup = {semantic_object.id: semantic_object for semantic_object in result.hir.objects}

        executed_steps: list[dict[str, Any]] = []
        for item in plan_items:
            target = str(item.get("target", ""))
            scope = str(item.get("scope", "general"))
            step = int(item.get("step", 0))
            candidate_id = str(item.get("candidate_id", f"candidate::{step}"))
            issue_type = str(item.get("issue_type", "unknown"))
            severity = str(item.get("severity", "medium"))
            affected_hir_paths = [str(path) for path in item.get("affected_hir_paths", []) if str(path)]
            candidate_object_ids = [str(object_id) for object_id in item.get("candidate_object_ids", []) if str(object_id)]
            recommended_action = str(item.get("recommended_action", ""))

            targeted_sections: list[dict[str, Any]] = []
            if scope == "section" and target in structure_lookup:
                section = structure_lookup[target]
                targeted_sections.append(
                    {
                        "section_id": section.id,
                        "title": section.title,
                        "page_start": section.page_start,
                        "page_end": section.page_end,
                    }
                )

            targeted_objects: list[dict[str, Any]] = []
            seen_object_ids: set[str] = set()

            for object_id in candidate_object_ids:
                semantic_object = object_lookup.get(object_id)
                if not semantic_object:
                    continue
                targeted_objects.append(
                    {
                        "object_id": semantic_object.id,
                        "page": semantic_object.page,
                        "kind": semantic_object.kind.value,
                    }
                )
                seen_object_ids.add(semantic_object.id)
                if len(targeted_objects) >= 6:
                    break

            if scope in {"register", "signal", "general", "relationship"}:
                lowered_target = target.lower()
                for semantic_object in result.hir.objects:
                    if semantic_object.id in seen_object_ids:
                        continue
                    content = semantic_object.content.lower()
                    if lowered_target and lowered_target in content:
                        targeted_objects.append(
                            {
                                "object_id": semantic_object.id,
                                "page": semantic_object.page,
                                "kind": semantic_object.kind.value,
                            }
                        )
                    if len(targeted_objects) >= 6:
                        break

            executed_steps.append(
                {
                    "step": step,
                    "candidate_id": candidate_id,
                    "scope": scope,
                    "target": target,
                    "issue_type": issue_type,
                    "severity": severity,
                    "affected_hir_paths": affected_hir_paths,
                    "candidate_object_ids": candidate_object_ids,
                    "recommended_action": recommended_action,
                    "strategy": item.get("strategy", ""),
                    "status": "previewed",
                    "targeted_sections": targeted_sections,
                    "targeted_objects": targeted_objects,
                }
            )

        return {
            "rerun_execution_preview_version": "1.0.0",
            "status": "ready" if executed_steps else "idle",
            "planned_steps": len(plan_items),
            "previewed_steps": len(executed_steps),
            "executed_steps": executed_steps,
        }
