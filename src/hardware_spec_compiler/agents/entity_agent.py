"""Hardware entity extraction agent."""

from hardware_spec_compiler.agents.base import TypedAgent
from hardware_spec_compiler.agents.models import AgentInput, EntityExtractionOutput


class HardwareEntityAgent(TypedAgent[AgentInput, EntityExtractionOutput]):
    """Extract typed entity candidate facts with source evidence."""

    agent_name = "hardware_entity_agent"
    prompt_version = "hardware-entity-agent-v1"
    output_model = EntityExtractionOutput

    def system_prompt(self) -> str:
        """Return the entity extraction prompt."""

        return (
            "Extract hardware entities only from provided source text. Use controlled entity "
            "types, include exact evidence quotes, and return only typed JSON."
        )
