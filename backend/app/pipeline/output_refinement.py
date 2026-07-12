from __future__ import annotations

from typing import Any

from app.config import DEFAULT_CONFIG
from app.llm_gateway import LLMGateway, LLMRequest
from app.prompt_registry import prompt_version_for


class OutputRefinementEngine:
    def __init__(self) -> None:
        self.config = DEFAULT_CONFIG
        self.llm_gateway = LLMGateway(self.config)

    def refine_markdown(self, markdown: str, run_metadata: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
        if self.config.hybrid_mode_enabled and self.config.llm_provider_enabled and not self.config.llm_stage_refinement_enabled:
            return markdown, {"status": "disabled"}
        if not self._llm_enabled():
            return markdown, {"status": "not_used"}

        response = self.llm_gateway.generate(
            LLMRequest(
                stage_name="output_markdown",
                prompt=(
                    "Polish readability of this markdown without changing facts. "
                    "Return strict JSON with key result_markdown.\n\n"
                    + markdown
                ),
                prompt_version=prompt_version_for("output_markdown"),
            )
        )
        if run_metadata is not None:
            run_metadata.setdefault("llm_calls", []).append(response.record.model_dump())

        if response.content.status != "success":
            return markdown, {"status": response.content.status, "error": response.content.error}

        result_markdown = response.content.result.get("result_markdown") if isinstance(response.content.result, dict) else None
        if not isinstance(result_markdown, str) or not result_markdown.strip():
            return markdown, {"status": "invalid_llm_payload"}
        if not self._is_safe_markdown_refinement(markdown, result_markdown):
            return markdown, {"status": "rejected_degraded"}
        return result_markdown, {"status": "success"}

    @staticmethod
    def _is_safe_markdown_refinement(original: str, refined: str) -> bool:
        # A refinement must preserve every level-2 section heading from the
        # deterministic markdown; otherwise the model likely dropped content
        # (e.g., returned a conversational reply) and we keep the source.
        original_headings = {
            line.strip() for line in original.splitlines() if line.strip().startswith("## ")
        }
        refined_headings = {
            line.strip() for line in refined.splitlines() if line.strip().startswith("## ")
        }
        if original_headings and not original_headings.issubset(refined_headings):
            return False
        # Guard against drastic content loss even when headings are present.
        if len(refined.strip()) < 0.5 * len(original.strip()):
            return False
        return True

    def refine_mermaid(self, mermaid_payload: dict[str, str], run_metadata: dict[str, Any] | None = None) -> tuple[dict[str, str], dict[str, Any]]:
        if self.config.hybrid_mode_enabled and self.config.llm_provider_enabled and not self.config.llm_stage_refinement_enabled:
            return mermaid_payload, {"status": "disabled"}
        return mermaid_payload, {
            "status": "not_required",
            "reason": "Deterministic Mermaid diagrams are already normalized and validation-safe.",
        }

    def _llm_enabled(self) -> bool:
        return bool(self.config.llm_global_enabled and self.config.llm_stage_refinement_enabled)
