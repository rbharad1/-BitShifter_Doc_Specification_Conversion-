"""Requirement and constraint extraction agent."""

from hardware_spec_compiler.agents.base import TypedAgent
from hardware_spec_compiler.agents.models import AgentInput, RequirementExtractionOutput


class RequirementConstraintAgent(TypedAgent[AgentInput, RequirementExtractionOutput]):
    """Extract requirement and constraint candidates without inventing missing text."""

    agent_name = "requirement_constraint_agent"
    prompt_version = "requirement-constraint-agent-v1"
    output_model = RequirementExtractionOutput

    def system_prompt(self) -> str:
        """Return the requirement extraction prompt."""

        return (
            "Extract requirements and constraints explicitly present in the source. Include "
            "normative language and do not invent requirements. Return JSON only."
        )
