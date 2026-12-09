"""Diagnosis agent — differential diagnosis grounded in retrieved evidence."""

from __future__ import annotations

from pydantic import BaseModel, Field

from acdss.agents.base import Agent, AgentInput, AgentOutput
from acdss.rag.pipeline import RagPipeline


class DifferentialItem(BaseModel):
    """One candidate diagnosis with a likelihood and supporting evidence."""

    condition: str
    likelihood: float = Field(ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)
    icd10: str | None = None


class DiagnosisOutput(AgentOutput):
    """Ranked differential diagnosis."""

    agent: str = "diagnosis"
    differential: list[DifferentialItem] = Field(default_factory=list)


class DiagnosisAgent(Agent[AgentInput, DiagnosisOutput]):
    """Generates a ranked differential using the RAG pipeline for grounding."""

    name = "diagnosis"

    SCHEMA = {
        "type": "object",
        "required": ["differential", "summary", "confidence"],
        "properties": {
            "differential": {"type": "array", "items": {
                "type": "object",
                "required": ["condition", "likelihood", "evidence"],
                "properties": {
                    "condition": {"type": "string"},
                    "likelihood": {"type": "number", "minimum": 0, "maximum": 1},
                    "evidence": {"type": "array", "items": {"type": "string"},
                                  "description": "evidence tags like E1, E2 from the context"},
                    "icd10": {"type": ["string", "null"]},
                }}},
            "summary": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "rationale": {"type": "string"},
        },
    }

    def __init__(self, llm, rag: RagPipeline | None = None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(llm)
        self.rag = rag  # external-corpus retrieval slots in here when built

    def run(self, inp: AgentInput) -> DiagnosisOutput:
        """Ranked differential grounded ONLY in the supplied evidence tags."""
        from acdss.llm.base import LLMMessage
        prompt = (inp.context.to_prompt_block()
                  + "\n\nTask: rank up to 5 candidate diagnoses for this patient. "
                    "For each, cite the evidence tags ([E1]...) that support it; "
                    "use only the evidence shown. "
                  + (inp.request or ""))
        out = self.llm.complete_json([LLMMessage(role="user", content=prompt)],
                                     schema=self.SCHEMA, system=self._system_prompt())
        items = [DifferentialItem(**d) for d in out.get("differential", [])
                 if isinstance(d, dict) and "condition" in d][:5]
        return DiagnosisOutput(
            differential=items,
            summary=str(out.get("summary", ""))[:500],
            confidence=float(out.get("confidence", 0.0) or 0.0),
            rationale=str(out.get("rationale", ""))[:500])
