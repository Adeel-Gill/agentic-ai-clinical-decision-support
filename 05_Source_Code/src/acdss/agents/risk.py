"""Risk-prediction agent — deterioration / mortality / readmission risk."""

from __future__ import annotations

from pydantic import Field

from acdss.agents.base import Agent, AgentInput, AgentOutput


class RiskOutput(AgentOutput):
    """Predicted risk scores by outcome."""

    agent: str = "risk"
    scores: dict[str, float] = Field(
        default_factory=dict, description="outcome -> probability in [0,1] (e.g. 'deterioration_24h')."
    )
    drivers: list[str] = Field(default_factory=list, description="Top contributing features.")


class RiskPredictionAgent(Agent[AgentInput, RiskOutput]):
    """Estimates risk from the patient record.

    May combine a trained model with LLM reasoning; keeps the model behind this
    seam so it can be swapped (logistic regression, gradient boosting, ...).
    """

    name = "risk"

    SCHEMA = {
        "type": "object",
        "required": ["scores", "drivers", "summary", "confidence"],
        "properties": {
            "scores": {"type": "object", "properties": {
                "mortality": {"type": "number", "minimum": 0, "maximum": 1},
                "prolonged_los": {"type": "number", "minimum": 0, "maximum": 1},
                "sepsis": {"type": "number", "minimum": 0, "maximum": 1},
                "icu_readmit_30d": {"type": "number", "minimum": 0, "maximum": 1}},
                "required": ["mortality", "prolonged_los", "sepsis", "icu_readmit_30d"]},
            "drivers": {"type": "array", "items": {"type": "string"}},
            "summary": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "rationale": {"type": "string"},
        },
    }

    def run(self, inp: AgentInput) -> RiskOutput:
        """LLM risk estimate over the four cohort outcomes, evidence-grounded."""
        from acdss.llm.base import LLMMessage
        prompt = (inp.context.to_prompt_block()
                  + "\n\nTask: estimate the probability of each outcome for this "
                    "patient (in-hospital mortality, prolonged ICU stay >7d, sepsis, "
                    "30-day ICU readmission). List the main clinical drivers, citing "
                    "evidence tags where applicable. " + (inp.request or ""))
        out = self.llm.complete_json([LLMMessage(role="user", content=prompt)],
                                     schema=self.SCHEMA, system=self._system_prompt())
        raw = out.get("scores") or {}
        scores = {k: min(1.0, max(0.0, float(v)))
                  for k, v in raw.items() if isinstance(v, (int, float))}
        return RiskOutput(
            scores=scores,
            drivers=[str(d)[:200] for d in out.get("drivers", [])][:8],
            summary=str(out.get("summary", ""))[:500],
            confidence=float(out.get("confidence", 0.0) or 0.0),
            rationale=str(out.get("rationale", ""))[:500])
