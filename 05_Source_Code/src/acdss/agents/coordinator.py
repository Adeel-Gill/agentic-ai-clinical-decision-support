"""Coordinator agent — routing and control.

Decides which agents to invoke and in what order for a given assessment, and
carries the shared plan. In the LangGraph wiring this maps to the entry/router
node.
"""

from __future__ import annotations

from pydantic import Field

from acdss.agents.base import Agent, AgentInput, AgentOutput


class CoordinatorInput(AgentInput):
    """Input for the coordinator."""


class CoordinatorOutput(AgentOutput):
    """Routing decision: the ordered agents to run next."""

    agent: str = "coordinator"
    next_agents: list[str] = Field(default_factory=list)


class CoordinatorAgent(Agent[CoordinatorInput, CoordinatorOutput]):
    """Routes the workflow across the specialist agents."""

    name = "coordinator"

    FULL_PATH = ["diagnosis", "risk", "treatment", "explanation", "verification"]

    def run(self, inp: CoordinatorInput) -> CoordinatorOutput:
        """Condition-triggered routing: stable cases short-circuit (latency/cost
        design, Chapter 3 section 3.4); alerted cases run the full DAG."""
        alerted = bool(inp.context.active_alerts)
        path = self.FULL_PATH if alerted else []
        return CoordinatorOutput(
            next_agents=path,
            summary=("full path: " + ", ".join(path)) if alerted else "stable - short-circuit",
            confidence=1.0,
            rationale="alerts present" if alerted else "no active alerts")
