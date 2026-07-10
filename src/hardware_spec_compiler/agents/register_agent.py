"""Register extraction agent."""

from hardware_spec_compiler.agents.base import TypedAgent
from hardware_spec_compiler.agents.models import AgentInput
from hardware_spec_compiler.extraction.hardware import DeterministicExtractionResult


class RegisterAgent(TypedAgent[AgentInput, DeterministicExtractionResult]):
    """Interpret ambiguous register prose after deterministic parsers have run."""

    agent_name = "register_agent"
    prompt_version = "register-agent-v1"
    output_model = DeterministicExtractionResult

    def system_prompt(self) -> str:
        """Return the register extraction prompt."""

        return (
            "Interpret ambiguous register content only. Preserve deterministic arithmetic "
            "fields and return the typed DeterministicExtractionResult JSON contract."
        )
