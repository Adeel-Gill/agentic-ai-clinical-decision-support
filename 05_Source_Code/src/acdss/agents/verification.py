"""Verification agent — safety and consistency gate.

Runs before any recommendation is surfaced. Deterministic by design (no LLM):
the gate's job is to *check* generation against retrieved evidence, and a check
performed by another generation would inherit the failure mode it polices. The
pilot's rule-based gate is the direct ancestor; the checks here extend it to
the structured agent outputs.

Checks:
1. evidence grounding — every evidence tag cited by diagnosis/explanation must
   resolve to a retrieved-evidence item that actually exists;
2. cross-agent consistency — treatment options require a non-empty differential;
3. confidence floor — upstream confidences below ``settings.min_confidence``
   are flagged;
4. HITL invariant — ``requires_human_review`` is always True (R13).
"""

from __future__ import annotations

import re

from pydantic import Field

from acdss.agents.base import Agent, AgentInput, AgentOutput
from acdss.config import settings


class VerificationInput(AgentInput):
    """The set of upstream outputs to verify."""

    upstream: dict[str, AgentOutput] = Field(default_factory=dict)


class VerificationOutput(AgentOutput):
    """Verdict of the safety/consistency gate."""

    agent: str = "verification"
    passed: bool = False
    violations: list[str] = Field(default_factory=list)
    requires_human_review: bool = True


class VerificationAgent(Agent[VerificationInput, VerificationOutput]):
    """Gates the workflow on safety and cross-agent consistency."""

    name = "verification"

    def run(self, inp: VerificationInput) -> VerificationOutput:
        violations: list[str] = []
        n_evidence = len(inp.context.retrieved_evidence)
        valid_tags = {f"[E{i}]" for i in range(1, n_evidence + 1)}

        diagnosis = inp.upstream.get("diagnosis")
        treatment = inp.upstream.get("treatment")
        explanation = inp.upstream.get("explanation")

        cited: set[str] = set()
        if diagnosis is not None:
            for item in getattr(diagnosis, "differential", []):
                for ev in item.evidence:
                    cited.update(re.findall(r"\[E\d+\]", ev) or
                                 ([f"[{ev}]"] if re.fullmatch(r"E\d+", ev) else []))
                    if not re.search(r"E\d+", ev) and ev not in inp.context.retrieved_evidence:
                        violations.append(f"diagnosis '{item.condition}': ungrounded evidence '{ev[:60]}'")
        if explanation is not None:
            cited.update(getattr(explanation, "citations", []))
        for tag in sorted(cited):
            if tag not in valid_tags:
                violations.append(f"citation {tag} does not resolve to retrieved evidence")

        if treatment is not None and getattr(treatment, "options", []):
            if diagnosis is None or not getattr(diagnosis, "differential", []):
                violations.append("treatment proposed without a differential diagnosis")

        for name, out in inp.upstream.items():
            if name in {"diagnosis", "risk", "treatment"} and out.confidence < settings.min_confidence:
                violations.append(f"{name} confidence {out.confidence:.2f} below floor {settings.min_confidence}")

        passed = not violations
        return VerificationOutput(
            passed=passed,
            violations=violations,
            requires_human_review=True,
            summary=("pass" if passed else f"blocked: {len(violations)} violation(s)"),
            confidence=1.0,
            rationale="deterministic checks: grounding, consistency, confidence floor")
