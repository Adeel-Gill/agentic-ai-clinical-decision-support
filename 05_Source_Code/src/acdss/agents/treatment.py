"""Treatment-recommendation agent — guideline-concordant options.

Outputs are suggestions for clinician review only. Interaction screening
against a live drug-interaction tool is a documented open seam: until the MCP
tool exists, cautions come from the model and are labeled as such.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from acdss.agents.base import Agent, AgentInput, AgentOutput
from acdss.llm.base import LLMMessage


class TreatmentOption(BaseModel):
    """A candidate intervention with its guideline basis and cautions."""

    intervention: str
    guideline_basis: str = ""
    cautions: list[str] = Field(default_factory=list)
    interaction_warnings: list[str] = Field(default_factory=list)


class TreatmentOutput(AgentOutput):
    """Ranked treatment options."""

    agent: str = "treatment"
    options: list[TreatmentOption] = Field(default_factory=list)


class TreatmentRecommendationAgent(Agent[AgentInput, TreatmentOutput]):
    """Recommends guideline-concordant options for clinician review."""

    name = "treatment"

    SCHEMA = {
        "type": "object",
        "required": ["options", "summary", "confidence"],
        "properties": {
            "options": {"type": "array", "items": {
                "type": "object",
                "required": ["intervention", "guideline_basis"],
                "properties": {
                    "intervention": {"type": "string"},
                    "guideline_basis": {"type": "string"},
                    "cautions": {"type": "array", "items": {"type": "string"}},
                }}},
            "summary": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "rationale": {"type": "string"},
        },
    }

    def run(self, inp: AgentInput) -> TreatmentOutput:
        prompt = (inp.context.to_prompt_block()
                  + "\n\nTask: propose up to 4 next clinical actions for this patient, "
                    "each with its guideline basis and cautions. Consider the current "
                    "medication list for interactions. Cite evidence tags where "
                    "applicable. " + (inp.request or ""))
        out = self.llm.complete_json([LLMMessage(role="user", content=prompt)],
                                     schema=self.SCHEMA, system=self._system_prompt())
        options = [TreatmentOption(**o) for o in out.get("options", [])
                   if isinstance(o, dict) and "intervention" in o][:4]
        return TreatmentOutput(
            options=options,
            summary=str(out.get("summary", ""))[:500],
            confidence=float(out.get("confidence", 0.0) or 0.0),
            rationale=str(out.get("rationale", ""))[:500])
