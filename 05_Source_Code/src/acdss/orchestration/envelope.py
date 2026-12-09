"""Message envelope — the provenance record every agent hop writes.

One envelope per agent execution, hub-and-spoke: the runner (hub) creates it,
the agent never talks to another agent directly. A full case is replayable
from its envelope log alone (Chapter 3 §3.4 audit-trail requirement).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Envelope(BaseModel):
    """Provenance for one agent execution."""

    trace_id: str
    case_id: str
    agent: str
    depends_on: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    model_version: str = ""
    started_utc: str = Field(default_factory=_now)
    finished_utc: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    summary: str = ""

    @classmethod
    def open(cls, case_id: str, agent: str, depends_on: list[str]) -> "Envelope":
        return cls(trace_id=uuid.uuid4().hex, case_id=case_id, agent=agent,
                   depends_on=depends_on)

    def close(self, *, summary: str, evidence_refs: list[str],
              model_version: str, input_tokens: int, output_tokens: int) -> "Envelope":
        self.finished_utc = _now()
        self.summary = summary[:500]
        self.evidence_refs = evidence_refs
        self.model_version = model_version
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        return self
