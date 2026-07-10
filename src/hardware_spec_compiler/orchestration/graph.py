"""Explicit state-machine orchestration for Phase 5 agentic extraction."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.agents.models import (
    AgentInput,
    AgentRunRecord,
    SectionClassificationOutput,
)
from hardware_spec_compiler.agents.structure_agent import StructureAgent
from hardware_spec_compiler.ast.models import ASTNodeType, DocumentAST
from hardware_spec_compiler.model_gateway.base import ModelGateway


class AgenticExtractionResult(BaseModel):
    """Serializable result of controlled agentic extraction stages."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)
    section_classifications: SectionClassificationOutput = Field(
        default_factory=SectionClassificationOutput
    )
    agent_runs: list[AgentRunRecord] = Field(default_factory=list)


class AgenticExtractionStateMachine:
    """Controlled agent runner; agents exchange typed models only."""

    def __init__(
        self, gateway: ModelGateway, temperature: float = 0.0, max_retries: int = 2
    ) -> None:
        self.structure_agent = StructureAgent(
            gateway, temperature=temperature, max_retries=max_retries
        )

    async def run(self, run_id: str, document_ast: DocumentAST) -> AgenticExtractionResult:
        """Run Phase 5 agentic extraction stages currently implemented."""

        classifications = SectionClassificationOutput()
        agent_runs: list[AgentRunRecord] = []
        for section in [
            node for node in document_ast.nodes if node.node_type == ASTNodeType.SECTION
        ]:
            output = await self.structure_agent.run(
                AgentInput(
                    run_id=run_id,
                    document_id=document_ast.document_id,
                    section_id=section.id,
                    section_title=section.title,
                    section_text=_section_text(document_ast, section.id),
                    source_node_ids=[section.id, *section.child_ids],
                )
            )
            classifications.classifications.extend(output.classifications)
            agent_runs.append(
                AgentRunRecord(
                    agent_name=self.structure_agent.agent_name,
                    prompt_version=self.structure_agent.prompt_version,
                    section_id=section.id,
                    model_name="model-gateway",
                    output_count=len(output.classifications),
                )
            )
        return AgenticExtractionResult(
            section_classifications=classifications,
            agent_runs=agent_runs,
        )


def _section_text(document_ast: DocumentAST, section_id: str) -> str:
    section = document_ast.node_by_id(section_id)
    texts = [section.normalized_text]
    for child_id in section.child_ids:
        child = document_ast.node_by_id(child_id)
        if child.normalized_text:
            texts.append(child.normalized_text)
    return "\n".join(text for text in texts if text)
