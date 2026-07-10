"""Candidate verification agent."""

from hardware_spec_compiler.agents.base import TypedAgent
from hardware_spec_compiler.agents.models import AgentInput, VerificationOutput


class VerificationAgent(TypedAgent[AgentInput, VerificationOutput]):
    """Attempt to disprove candidate facts before acceptance."""

    agent_name = "verification_agent"
    prompt_version = "verification-agent-v1"
    output_model = VerificationOutput

    def system_prompt(self) -> str:
        """Return the verification prompt."""

        return (
            "Verify candidate hardware facts against exact evidence. Attempt to disprove "
            "unsupported claims. Use only allowed verification statuses and return JSON only."
        )
