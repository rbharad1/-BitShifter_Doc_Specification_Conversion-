"""Relationship extraction agent."""

from hardware_spec_compiler.agents.base import TypedAgent
from hardware_spec_compiler.agents.models import AgentInput, RelationshipExtractionOutput


class RelationshipAgent(TypedAgent[AgentInput, RelationshipExtractionOutput]):
    """Extract typed relationships between existing candidate entities."""

    agent_name = "relationship_agent"
    prompt_version = "relationship-agent-v1"
    output_model = RelationshipExtractionOutput

    def system_prompt(self) -> str:
        """Return the relationship extraction prompt."""

        return (
            "Identify relationships only between provided entities. Use only controlled "
            "relationship types, preserve direction, include evidence, and return JSON only."
        )
