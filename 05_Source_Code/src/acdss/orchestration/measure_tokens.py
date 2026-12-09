"""Tokens-per-stay measurement on the open MIMIC-IV demo (zero API cost).

Bridges the pilot's timelines into the agent loop (Timeline -> PatientRecord,
pilot retrieval -> runner retriever) and runs every demo stay through the full
loop against the deterministic mock. Input-token counts are real (the prompts
are the real prompts); output tokens are canned, so cost projection applies a
reasoning-output margin instead. Writes aggregates only.

Run:  python -m acdss.orchestration.measure_tokens --data <demo_root> --out <dir>
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from acdss.data.mimic_loader import PatientRecord, VitalSign
from acdss.llm.mock_client import MockLLMClient
from acdss.memory.clinical_context import ClinicalContext
from acdss.orchestration.runner import CaseRunner
from acdss.pilot.retrieval import retrieve
from acdss.pilot.timeline import Timeline, build_timelines

# gpt-5-mini list prices (USD per 1M tokens) and a 4x margin on output for
# reasoning tokens the mock cannot see.
PRICE_IN, PRICE_OUT, OUT_MARGIN = 0.25, 2.00, 4.0


def record_from_timeline(tl: Timeline, at: pd.Timestamp) -> tuple[PatientRecord, str]:
    """(Patient snapshot at time ``at``, history summary) from the pilot timeline."""
    ev = tl.events[tl.events.t <= at]

    def _series(etype: str) -> list[VitalSign]:
        rows = ev[(ev.etype == etype) & ev.value.notna()]
        return [VitalSign(label=r.label, value=float(r.value), unit=r.unit,
                          charttime=r.t.to_pydatetime()) for r in rows.itertuples()]

    meds = ev[ev.etype == "med"].label.dropna().unique().tolist()
    priors = ev[ev.etype == "prior_admission"]
    history = (f"{len(priors)} prior admission(s): "
               + ", ".join(priors.label.astype(str).tolist()[:5])) if len(priors) else ""
    return PatientRecord(
        patient_id=str(tl.stay_id), age=tl.anchor_age, sex=tl.gender,
        vitals=_series("vital"), labs=_series("lab"),
        medications=[str(m) for m in meds[:20]],
    ), history


def make_retriever(tl: Timeline, at: pd.Timestamp, k: int = 8):
    """Bind the pilot's timestamp-aware retrieval as the runner's retriever."""
    def _retrieve(ctx: ClinicalContext) -> list[str]:
        hits = retrieve(tl, at, k=k, intent="abnormal")
        return [f"{r.source}:{r.label}={r.value}{r.unit or ''}@{r.t:%m-%d %H:%M}"
                for r in hits.itertuples()]
    return _retrieve


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="extracted demo root")
    ap.add_argument("--hours", type=float, default=24.0, help="decision point after ICU intime")
    ap.add_argument("--out", required=True, help="directory for the aggregate JSON")
    args = ap.parse_args()

    timelines, _ = build_timelines(args.data)
    per_case: list[dict] = []
    for stay_id, tl in timelines.items():
        at = tl.intime + pd.Timedelta(hours=args.hours)
        patient, history = record_from_timeline(tl, at)
        ctx = ClinicalContext(patient=patient, history_summary=history)
        runner = CaseRunner(MockLLMClient(), retriever=make_retriever(tl, at))
        result = runner.run_case(ctx)
        per_case.append({"alerted": not result.short_circuited,
                         "in": result.total_input_tokens,
                         "out": result.total_output_tokens})

    alerted = [c for c in per_case if c["alerted"]]
    tin = [c["in"] for c in alerted] or [0]
    mean_in = statistics.mean(tin)
    p95_in = sorted(tin)[max(0, int(len(tin) * 0.95) - 1)]
    mean_out_billed = statistics.mean([c["out"] for c in alerted] or [0]) * OUT_MARGIN
    cost_case = mean_in / 1e6 * PRICE_IN + mean_out_billed / 1e6 * PRICE_OUT
    report = {
        "computed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "demo_stays": len(per_case),
        "alerted_fraction": round(len(alerted) / len(per_case), 3),
        "input_tokens_per_alerted_case": {"mean": round(mean_in), "p95": p95_in,
                                          "min": min(tin), "max": max(tin)},
        "output_margin": OUT_MARGIN,
        "projected_cost_usd": {"per_alerted_case": round(cost_case, 5),
                               "cohort_500_all_alerted": round(500 * cost_case, 2)},
        "pricing_usd_per_mtok": {"input": PRICE_IN, "output": PRICE_OUT},
        "note": ("mock run on the open demo; input tokens are real prompt sizes, "
                 "output tokens are canned and covered by the margin"),
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tokens_per_stay.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
