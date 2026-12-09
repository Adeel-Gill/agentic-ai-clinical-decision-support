"""Planner agent — decomposes an assessment into ordered sub-tasks."""

from __future__ import annotations

from pydantic import Field

from acdss.agents.base import Agent, AgentInput, AgentOutput


class PlanStep(AgentOutput):
    """A single planned step (agent + task)."""

    agent: str
    task: str = ""


class PlannerOutput(AgentOutput):
    """The ordered plan."""

    agent: str = "planner"
    steps: list[PlanStep] = Field(default_factory=list)


class PlannerAgent(Agent[AgentInput, PlannerOutput]):
    """Produces the assessment plan the Coordinator executes."""

    name = "planner"

    def run(self, inp: AgentInput) -> PlannerOutput:
        """Deterministic assessment plan (documented simplification: the
        prototype's task decomposition is fixed; LLM-generated planning is a
        scale-out option, not exercised, to keep per-case cost bounded)."""
        steps = [
            PlanStep(agent="data_retrieval", task="retrieve timestamp-aware patient evidence"),
            PlanStep(agent="monitoring", task="trend vitals and raise alerts"),
            PlanStep(agent="coordinator", task="route by condition"),
        ]
        return PlannerOutput(steps=steps, summary="fixed 3-step assessment plan",
                             confidence=1.0, rationale="deterministic prototype plan")
