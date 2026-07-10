"""Diagram planning agent."""

from hardware_spec_compiler.agents.base import TypedAgent
from hardware_spec_compiler.agents.models import AgentInput, DiagramPlanningOutput


class DiagramPlanningAgent(TypedAgent[AgentInput, DiagramPlanningOutput]):
    """Select verified graph data for deterministic Mermaid renderers."""

    agent_name = "diagram_planning_agent"
    prompt_version = "diagram-planning-agent-v1"
    output_model = DiagramPlanningOutput

    def system_prompt(self) -> str:
        """Return the diagram planning prompt."""

        return (
            "Plan diagrams by selecting verified entities and relationships. Do not generate "
            "Mermaid syntax. Return DiagramSpecification JSON only."
        )
