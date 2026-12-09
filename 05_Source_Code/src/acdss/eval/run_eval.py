"""Evaluation runner — executes arms over the cohort split with a budget guard.

Per-case outputs (model text about real patients) are written OUTSIDE the
repository (R8); only aggregates produced later by the metrics module enter it.

Design:
  * stay-major task order: if the cost cap trips, every arm holds the same
    prefix of stays, so paired comparisons remain valid;
  * resumable: a (arm, stay) already present in ``<out>/<arm>.jsonl`` is skipped;
  * one LLM client per case (the client's ``last_usage`` is not thread-safe);
  * A3 is never run (identical to B3 — see configs/README); A1 is derived from
    B3's logged outputs by the metrics module (the gate is deterministic, no LLM);
    A4 is run only for stays B3's coordinator short-circuited.

Run:  python -m acdss.eval.run_eval --timelines <pkl> --manifest <csv> --out <dir>
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from acdss.config import settings
from acdss.eval.arms import load_config, run_arm
from acdss.llm.factory import build_llm_client
from acdss.memory.clinical_context import ClinicalContext
from acdss.orchestration.measure_tokens import make_retriever, record_from_timeline
from acdss.rag.pipeline import RagPipeline

PRICE_IN, PRICE_OUT = 0.25, 2.00  # gpt-5-mini USD per 1M tokens
DEFAULT_ARMS = ["B3", "B2", "A2", "B1", "B0"]

# Providers allowed to receive credentialed MIMIC-IV data. PhysioNet's policy
# (physionet.org/news/post/gpt-responsible-use) prohibits sending it through
# APIs such as OpenAI's own; it names Azure OpenAI (with human-review opt-out),
# Amazon Bedrock, Gemini via Vertex AI and Anthropic Claude as acceptable.
# Local inference shares nothing. Free hosted tiers (groq/github) are excluded.
CREDENTIALED_OK = {"mock", "ollama", "local", "anthropic"}


def check_provider(provider: str) -> None:
    if provider not in CREDENTIALED_OK:
        raise SystemExit(
            f"REFUSING: llm_provider={provider!r} may not receive credentialed MIMIC-IV data "
            f"under the PhysioNet DUA. Allowed: {sorted(CREDENTIALED_OK)}.")


class Runner:
    def __init__(self, args: argparse.Namespace) -> None:
        check_provider(settings.llm_provider)
        self.args = args
        self.out = Path(args.out)
        self.out.mkdir(parents=True, exist_ok=True)
        with open(args.timelines, "rb") as f:
            self.timelines = pickle.load(f)
        m = pd.read_csv(args.manifest)
        self.stay_ids = [int(s) for s in m[m.split == args.split].stay_id]
        self.cfgs = {a: load_config(Path(args.configs) / f"{a}.json")
                     for a in set(args.arms) | {"A4"}}
        self.rag = RagPipeline(corpus_dir=args.guidelines)
        self.rag._load()  # preload: lazy init is not thread-safe
        self.lock = threading.Lock()
        self.spent = 0.0
        self.stopped = False
        self.done: dict[str, set[int]] = {}
        for arm in self.cfgs:
            path = self.out / f"{arm}.jsonl"
            rows = ([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
                    if path.exists() else [])
            self.done[arm] = {r["stay_id"] for r in rows}
            self.spent += sum(r.get("cost_usd", 0.0) for r in rows)

    def _case(self, arm: str, stay_id: int) -> dict:
        tl = self.timelines[stay_id]
        at = tl.intime + pd.Timedelta(hours=self.args.hours)
        patient, history = record_from_timeline(tl, at)
        patient.patient_id = "case"  # never send MIMIC identifiers to a model
        ctx = ClinicalContext(patient=patient, history_summary=history)
        llm = build_llm_client(settings)
        t0 = time.perf_counter()
        row = {"arm": arm, "stay_id": stay_id, "model": getattr(llm, "model", "mock"),
               "reasoning_effort": getattr(llm, "reasoning_effort", "")}
        try:
            res = run_arm(self.cfgs[arm], llm, ctx, retriever=make_retriever(tl, at),
                          rag=self.rag)
            row.update(ok=True, result=res.model_dump(),
                       cost_usd=res.input_tokens / 1e6 * PRICE_IN
                       + res.output_tokens / 1e6 * PRICE_OUT)
        except Exception as exc:  # recorded, never silently dropped
            row.update(ok=False, error=f"{type(exc).__name__}: {exc}"[:300], cost_usd=0.0)
        row["wall_s"] = round(time.perf_counter() - t0, 1)
        return row

    def _task(self, arm: str, stay_id: int) -> None:
        with self.lock:
            if self.stopped or stay_id in self.done[arm]:
                return
            if self.spent >= self.args.cap_usd:
                self.stopped = True
                print(f"BUDGET CAP ${self.args.cap_usd} reached - stopping", flush=True)
                return
        row = self._case(arm, stay_id)
        with self.lock:
            self.spent += row["cost_usd"]
            self.done[arm].add(stay_id)
            with open(self.out / f"{arm}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            n = sum(len(v) for v in self.done.values())
            print(f"[{arm} {stay_id}] ok={row['ok']} ${row['cost_usd']:.4f} "
                  f"total=${self.spent:.2f} cases={n}", flush=True)

    def run(self) -> None:
        tasks = [(a, s) for s in self.stay_ids for a in self.args.arms]
        with ThreadPoolExecutor(self.args.workers) as pool:
            list(pool.map(lambda t: self._task(*t), tasks))
        # A4: only stays B3's coordinator short-circuited need a fresh run.
        b3 = self.out / "B3.jsonl"
        if "B3" in self.args.arms and b3.exists() and not self.stopped:
            rows = [json.loads(line) for line in b3.open(encoding="utf-8")]
            short = [r["stay_id"] for r in rows
                     if r["ok"] and r["result"]["short_circuited"]]
            with ThreadPoolExecutor(self.args.workers) as pool:
                list(pool.map(lambda s: self._task("A4", s), short))
        meta = {
            "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "model": settings.model_name, "reasoning_effort": settings.reasoning_effort,
            "split": self.args.split, "n_stays": len(self.stay_ids),
            "arms_run": self.args.arms, "decision_point_hours": self.args.hours,
            "spent_usd": round(self.spent, 4), "cap_usd": self.args.cap_usd,
            "budget_stopped": self.stopped,
            "completed": {a: len(v) for a, v in self.done.items()},
            "derivations": {"A1": "B3 outputs, gate bypassed (deterministic gate, no LLM)",
                            "A3": "not exercised - identical to B3, no persistent memory",
                            "A4": "run only for stays the B3 coordinator short-circuited"},
        }
        (self.out / "run_meta.json").write_text(json.dumps(meta, indent=2))
        print(json.dumps(meta, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--timelines", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--split", default="test")
    ap.add_argument("--arms", nargs="+", default=DEFAULT_ARMS)
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--cap-usd", type=float, default=8.5)
    ap.add_argument("--configs", default=str(Path(__file__).parents[4] / "06_Experiments" / "configs"))
    ap.add_argument("--guidelines", default=settings.guidelines_path)
    args = ap.parse_args()
    if "agentic-ai-clinical-decision-support" in os.path.abspath(args.out):
        raise SystemExit("REFUSING: per-case outputs must live outside the repository (R8).")
    Runner(args).run()


if __name__ == "__main__":
    main()
