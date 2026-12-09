"""Explanation agent — clinician-facing rationale.

Synthesizes the other agents' outputs into a transparent, citation-backed
explanation supporting the recommendation (interpretability requirement).
Citations are the evidence tags ([E1]...) carried by the upstream outputs, so
the narrative can be audited against the retrieved evidence, not reconstructed
after the fact.
"""

from __future__ import annotations

import re

from pydantic import Field

from acdss.agents.base import Agent, AgentInput, AgentOutput
from acdss.llm.base import LLMMessage


class ExplanationInput(AgentInput):
    """Explanation input: the upstream agent outputs to synthesize."""

    upstream: dict[str, AgentOutput] = Field(default_factory=dict)


class ExplanationOutput(AgentOutput):
    """Human-readable rationale with citations."""

    agent: str = "explanation"
    narrative: str = ""
    citations: list[str] = Field(default_factory=list)


class ExplanationAgent(Agent[ExplanationInput, ExplanationOutput]):
    """Turns structured findings into a reviewable narrative."""

    name = "explanation"

    def run(self, inp: ExplanationInput) -> ExplanationOutput:
        findings = "\n".join(
            f"{name.upper()}: {out.summary or out.rationale}"
            for name, out in inp.upstream.items() if out.summary or out.rationale)
        prompt = (inp.context.to_prompt_block()
                  + "\n\nFINDINGS:\n" + findings
                  + "\n\nTask: write a concise (<=150 words) clinician-facing rationale "
                    "for the findings above. Keep every evidence tag ([E1]...) you rely "
                    "on inline in the text. Do not introduce facts absent from the "
                    "context or findings.")
        r = self.llm.complete([LLMMessage(role="user", content=prompt)],
                              system=self._system_prompt(), max_tokens=900)
        narrative = r.text.strip()
        citations = sorted(set(re.findall(r"\[E\d+\]", narrative)))
        return ExplanationOutput(
            narrative=narrative,
            citations=citations,
            summary=narrative[:200],
            confidence=1.0 if citations else 0.5,
            rationale="synthesis of upstream findings; citations preserved inline")
