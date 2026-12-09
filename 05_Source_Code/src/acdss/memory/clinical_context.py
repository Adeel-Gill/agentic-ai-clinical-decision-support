"""Clinical context assembly (Layer 2 — Memory).

Builds the structured, token-budgeted context object handed to the agents for a
given patient: the current record, relevant history, and retrieved evidence.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from acdss.data.mimic_loader import PatientRecord

_MAX_SERIES = 12      # latest observations per block
_MAX_EVIDENCE = 8     # retrieved evidence items
_MAX_ITEM_CHARS = 300


class ClinicalContext(BaseModel):
    """Everything an agent needs to reason about one patient at one point in time."""

    patient: PatientRecord
    history_summary: str = ""
    retrieved_evidence: list[str] = Field(default_factory=list)
    active_alerts: list[str] = Field(default_factory=list)

    def to_prompt_block(self) -> str:
        """Render the context as a compact text block for an LLM prompt.

        Hard-capped per section so prompt size (and therefore cost) is bounded
        regardless of how much the record holds.
        """
        p = self.patient
        lines = [f"PATIENT {p.patient_id} | age {p.age} | sex {p.sex} | "
                 f"admission dx: {p.admission_dx or 'n/a'}"]
        if p.problem_list:
            lines.append("PROBLEMS: " + "; ".join(p.problem_list[:10]))
        if p.medications:
            lines.append("MEDICATIONS: " + "; ".join(p.medications[:10]))
        for title, series in (("VITALS", p.vitals), ("LABS", p.labs)):
            if series:
                latest = sorted(series, key=lambda v: v.charttime)[-_MAX_SERIES:]
                lines.append(title + ": " + "; ".join(
                    f"{v.label}={v.value}{v.unit or ''}@{v.charttime:%m-%d %H:%M}"
                    for v in latest))
        if self.history_summary:
            lines.append("HISTORY: " + self.history_summary[:600])
        if self.active_alerts:
            lines.append("ALERTS: " + "; ".join(self.active_alerts[:6]))
        if self.retrieved_evidence:
            lines.append("EVIDENCE:")
            for i, ev in enumerate(self.retrieved_evidence[:_MAX_EVIDENCE], 1):
                lines.append(f"  [E{i}] {ev[:_MAX_ITEM_CHARS]}")
        return "\n".join(lines)
