"""Case runner — plain-Python hub-and-spoke orchestration (Layer 4).

Executes one assessment: plan -> retrieve -> monitor -> route -> (diagnosis,
risk) -> treatment -> explanation -> verification gate. Every hop writes an
:class:`~acdss.orchestration.envelope.Envelope`, so the case is replayable from
the envelope log alone, and per-agent token usage is metered for cost control.

This direct implementation carries the DAG semantics of ``graph.py``'s
LangGraph outline (condition-triggered routing, verification gate, HITL
invariant) without the framework dependency; the LangGraph wiring remains the
documented scale-out option.
"""

from __future__ import annotations

import uuid
from typing import Any, Callable

from pydantic import BaseModel, Field

from acdss.agents.base import AgentInput, AgentOutput
from acdss.agents.coordinator import CoordinatorAgent, CoordinatorInput
from acdss.agents.data_retrieval import DataRetrievalAgent
from acdss.agents.diagnosis import DiagnosisAgent
from acdss.agents.explanation import ExplanationAgent, ExplanationInput
from acdss.agents.monitoring import MonitoringAgent
from acdss.agents.planner import PlannerAgent
from acdss.agents.risk import RiskPredictionAgent
from acdss.agents.treatment import TreatmentRecommendationAgent
from acdss.agents.verification import VerificationAgent, VerificationInput
from acdss.llm.base import LLMClient
from acdss.memory.clinical_context import ClinicalContext
from acdss.orchestration.envelope import Envelope


class CaseResult(BaseModel):
    """Outcome of one assessment run."""

    case_id: str
    short_circuited: bool
    verified: bool = False
    requires_human_review: bool = True
    outputs: dict[str, Any] = Field(default_factory=dict)
    envelopes: list[Envelope] = Field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0


class CaseRunner:
    """Hub: owns the agents, routes messages, writes the envelope log."""

    def __init__(self, llm: LLMClient,
                 retriever: Callable[[ClinicalContext], list[str]] | None = None,
                 *, flat: bool = False, verify: bool = True) -> None:
        self.llm = llm
        self.flat = flat        # A4 ablation: fixed full sequence, no routing
        self.verify = verify    # A1/B2: verification gate off
        self.agents = {
            "planner": PlannerAgent(llm),
            "data_retrieval": DataRetrievalAgent(llm, retriever=retriever),
            "monitoring": MonitoringAgent(llm),
            "coordinator": CoordinatorAgent(llm),
            "diagnosis": DiagnosisAgent(llm),
            "risk": RiskPredictionAgent(llm),
            "treatment": TreatmentRecommendationAgent(llm),
            "explanation": ExplanationAgent(llm),
            "verification": VerificationAgent(llm),
        }

    # -- token metering over the seam's accounting ------------------------
    def _usage(self) -> tuple[int, int]:
        last = getattr(self.llm, "last_usage", None)
        if last:
            return int(last.get("input_tokens", 0)), int(last.get("output_tokens", 0))
        if hasattr(self.llm, "total_input_tokens"):  # mock keeps running totals
            return self.llm.total_input_tokens, self.llm.total_output_tokens
        return 0, 0

    def _step(self, result: CaseResult, name: str, inp: AgentInput,
              depends_on: list[str]) -> AgentOutput:
        env = Envelope.open(result.case_id, name, depends_on)
        before = self._usage()
        out = self.agents[name].run(inp)
        after = self._usage()
        din = max(0, after[0] - before[0]) if hasattr(self.llm, "total_input_tokens") else after[0]
        dout = max(0, after[1] - before[1]) if hasattr(self.llm, "total_output_tokens") else after[1]
        is_llm_step = name in {"diagnosis", "risk", "treatment", "explanation"}
        env.close(summary=out.summary,
                  evidence_refs=list(inp.context.retrieved_evidence),
                  model_version=getattr(self.llm, "model", "none"),
                  input_tokens=din if is_llm_step else 0,
                  output_tokens=dout if is_llm_step else 0)
        result.envelopes.append(env)
        result.outputs[name] = out
        if is_llm_step:
            result.total_input_tokens += env.input_tokens
            result.total_output_tokens += env.output_tokens
        return out

    def run_case(self, context: ClinicalContext, request: str = "") -> CaseResult:
        """Run one assessment end-to-end and return the full case record."""
        result = CaseResult(case_id=uuid.uuid4().hex, short_circuited=False)
        base = AgentInput(context=context, request=request)

        self._step(result, "planner", base, [])
        self._step(result, "data_retrieval", base, ["planner"])
        self._step(result, "monitoring", base, ["data_retrieval"])
        route = self._step(result, "coordinator",
                           CoordinatorInput(context=context, request=request),
                           ["monitoring"])
        path = list(CoordinatorAgent.FULL_PATH) if self.flat else list(route.next_agents)
        if not self.verify and "verification" in path:
            path.remove("verification")

        if not path:
            result.short_circuited = True
            return result

        upstream: dict[str, AgentOutput] = {}
        for name in path:
            if name == "explanation":
                out = self._step(result, name,
                                 ExplanationInput(context=context, upstream=dict(upstream)),
                                 sorted(upstream))
            elif name == "verification":
                out = self._step(result, name,
                                 VerificationInput(context=context, upstream=dict(upstream)),
                                 sorted(upstream))
                result.verified = bool(getattr(out, "passed", False))
                result.requires_human_review = bool(
                    getattr(out, "requires_human_review", True))
            else:
                out = self._step(result, name, base, ["coordinator"])
            upstream[name] = out
        return result
