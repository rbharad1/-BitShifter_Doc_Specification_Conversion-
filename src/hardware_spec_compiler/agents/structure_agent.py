"""Structure agent for section classification."""

from hardware_spec_compiler.agents.base import TypedAgent
from hardware_spec_compiler.agents.models import AgentInput, SectionClassificationOutput


class StructureAgent(TypedAgent[AgentInput, SectionClassificationOutput]):
    """Classify sections using only allowed section labels."""

    agent_name = "structure_agent"
    prompt_version = "structure-agent-v1"
    output_model = SectionClassificationOutput

    def system_prompt(self) -> str:
        """Return the structure classification prompt."""

        return (
            "Classify the provided hardware specification section. Return only JSON matching "
            "SectionClassificationOutput. Use only allowed labels and do not rewrite content."
        )
