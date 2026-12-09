"""Arm dispatcher — runs one case under one evaluation configuration.

Configs are the JSON files in ``06_Experiments/configs/`` (the canonical
record of each arm); this module maps their flags onto the implementation:

  multi_agent false        -> one schema-constrained LLM call (B0/B1)
  corpus "guidelines"      -> RagPipeline chunks injected as evidence
  corpus "+timeline"       -> the pilot retriever is bound as well (B3)
  verification false       -> the gate is skipped (B2, A1)
  coordination "flat"      -> fixed full sequence, no routing (B2, A4)
  memory false             -> no cross-case state; the prototype implements
                              none, so this flag records scope, not a switch.

Every arm returns the same normalized shape so metrics code never branches
on the arm.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from acdss.llm.base import LLMClient, LLMMessage
from acdss.memory.clinical_context import ClinicalContext
from acdss.orchestration.runner import CaseRunner
from acdss.rag.pipeline import RagPipeline

SINGLE_CALL_SCHEMA = {
    "type": "object",
    "required": ["scores", "differential", "actions", "summary", "confidence"],
    "properties": {
        "scores": {"type": "object",
                   "required": ["mortality", "prolonged_los", "sepsis", "icu_readmit_30d"],
                   "properties": {k: {"type": "number", "minimum": 0, "maximum": 1}
                                  for k in ("mortality", "prolonged_los", "sepsis",
                                            "icu_readmit_30d")}},
        "differential": {"type": "array", "items": {
            "type": "object", "required": ["condition", "likelihood"],
            "properties": {"condition": {"type": "string"},
                           "likelihood": {"type": "number", "minimum": 0, "maximum": 1}}}},
        "actions": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
}


class ArmResult(BaseModel):
    """Normalized per-case result, identical across arms."""

    arm: str
    scores: dict[str, float] = Field(default_factory=dict)          # T1-T4
    differential: list[dict[str, Any]] = Field(default_factory=list)  # T5
    actions: list[str] = Field(default_factory=list)                 # T6
    verified: bool | None = None       # None where the arm has no gate
    violations: list[str] = Field(default_factory=list)
    short_circuited: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    raw: dict[str, Any] = Field(default_factory=dict)


def load_config(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _guideline_evidence(context: ClinicalContext, rag: RagPipeline, top_n: int = 4) -> list[str]:
    query = " ".join(filter(None, [
        context.patient.admission_dx or "",
        " ".join(v.label for v in context.patient.vitals[-6:]),
        " ".join(context.active_alerts)])) or "deterioration sepsis escalation"
    return [f"guideline/{c.source}: {c.text}" for c in rag.query(query, top_n=top_n).chunks]


def run_arm(cfg: dict[str, Any], llm: LLMClient, context: ClinicalContext,
            retriever=None, rag: RagPipeline | None = None) -> ArmResult:
    """Run one case under the arm described by ``cfg``."""
    arm = cfg["arm"]
    corpus = cfg.get("corpus", "none")

    if "guidelines" in corpus:
        for item in _guideline_evidence(context, rag or RagPipeline()):
            if item not in context.retrieved_evidence:
                context.retrieved_evidence.append(item)

    if not cfg.get("multi_agent", False):
        # B0/B1: one call, same output surface as the full framework.
        prompt = (context.to_prompt_block()
                  + "\n\nTask: for this patient give (1) the probability of each "
                    "outcome (in-hospital mortality, prolonged ICU stay >7d, sepsis, "
                    "30-day ICU readmission), (2) up to 5 candidate diagnoses with "
                    "likelihoods, (3) up to 4 next clinical actions.")
        before_in = getattr(llm, "total_input_tokens", 0)
        before_out = getattr(llm, "total_output_tokens", 0)
        out = llm.complete_json([LLMMessage(role="user", content=prompt)],
                                schema=SINGLE_CALL_SCHEMA,
                                system="You are a clinical decision-support assistant. "
                                       "Ground every statement in the data shown.")
        last = getattr(llm, "last_usage", None) or {}
        return ArmResult(
            arm=arm,
            scores={k: float(v) for k, v in (out.get("scores") or {}).items()
                    if isinstance(v, (int, float))},
            differential=list(out.get("differential") or []),
            actions=[str(a) for a in out.get("actions") or []],
            input_tokens=int(last.get("input_tokens", 0)
                             or getattr(llm, "total_input_tokens", 0) - before_in),
            output_tokens=int(last.get("output_tokens", 0)
                              or getattr(llm, "total_output_tokens", 0) - before_out),
            raw=out)

    runner = CaseRunner(
        llm,
        retriever=retriever if "timeline" in corpus else None,
        flat=cfg.get("coordination", "orchestrated") == "flat",
        verify=cfg.get("verification", False))
    result = runner.run_case(context)
    risk = result.outputs.get("risk")
    diagnosis = result.outputs.get("diagnosis")
    treatment = result.outputs.get("treatment")
    verification = result.outputs.get("verification")
    return ArmResult(
        arm=arm,
        scores=dict(getattr(risk, "scores", {}) or {}),
        differential=[d.model_dump() for d in getattr(diagnosis, "differential", [])],
        actions=[o.intervention for o in getattr(treatment, "options", [])],
        verified=result.verified if verification is not None else None,
        violations=list(getattr(verification, "violations", [])),
        short_circuited=result.short_circuited,
        input_tokens=result.total_input_tokens,
        output_tokens=result.total_output_tokens,
        raw={"envelopes": [e.model_dump() for e in result.envelopes]})
