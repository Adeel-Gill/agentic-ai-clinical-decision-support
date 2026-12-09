"""Harness tests: resume, budget cap, error capture (mock provider, zero cost)."""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path

import pandas as pd

from acdss.eval import run_eval
from acdss.pilot.timeline import Timeline

CONFIGS = Path(__file__).parents[2] / "06_Experiments" / "configs"
GUIDELINES = Path(__file__).parents[1] / "data" / "guidelines"
T0 = pd.Timestamp("2020-01-01 08:00")


def _fixture(tmp_path: Path, n: int = 4) -> argparse.Namespace:
    rows = [(T0 + pd.Timedelta(hours=h), "vital", "heart_rate", 80.0 + 12 * h, "bpm", None,
             "icu/chartevents", h) for h in range(1, 10)]
    ev = pd.DataFrame(rows, columns=["t", "etype", "label", "value", "unit", "abnormal",
                                     "source", "source_row"])
    tls = {100 + i: Timeline(subject_id=i, hadm_id=i, stay_id=100 + i, intime=T0, outtime=T0,
                             hospital_expire_flag=0, anchor_age=60, gender="F", events=ev)
           for i in range(n)}
    pkl = tmp_path / "tl.pkl"
    pkl.write_bytes(pickle.dumps(tls))
    man = tmp_path / "m.csv"
    pd.DataFrame({"stay_id": list(tls), "split": "test"}).to_csv(man, index=False)
    return argparse.Namespace(timelines=str(pkl), manifest=str(man), out=str(tmp_path / "runs"),
                              split="test", arms=["B0", "B3"], hours=24.0, workers=2,
                              cap_usd=100.0, configs=str(CONFIGS), guidelines=str(GUIDELINES))


def test_runs_all_arms_and_resumes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(run_eval.settings, "llm_provider", "mock")
    args = _fixture(tmp_path)
    run_eval.Runner(args).run()
    for arm in ("B0", "B3"):
        lines = (Path(args.out) / f"{arm}.jsonl").read_text().splitlines()
        assert len(lines) == 4 and all(json.loads(x)["ok"] for x in lines)
    run_eval.Runner(args).run()  # second pass must add nothing
    assert len((Path(args.out) / "B3.jsonl").read_text().splitlines()) == 4


def test_budget_cap_stops_cleanly(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(run_eval.settings, "llm_provider", "mock")
    args = _fixture(tmp_path)
    args.cap_usd, args.workers = 0.0, 1
    r = run_eval.Runner(args)
    r.run()
    assert r.stopped and not (Path(args.out) / "B3.jsonl").exists()
    assert json.loads((Path(args.out) / "run_meta.json").read_text())["budget_stopped"]


def test_case_error_is_recorded_not_dropped(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(run_eval.settings, "llm_provider", "mock")
    args = _fixture(tmp_path, n=1)
    args.arms = ["B3"]
    monkeypatch.setattr(run_eval, "run_arm",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    run_eval.Runner(args).run()
    row = json.loads((Path(args.out) / "B3.jsonl").read_text().splitlines()[0])
    assert row["ok"] is False and "boom" in row["error"]


def test_refuses_providers_barred_by_the_dua(tmp_path: Path, monkeypatch) -> None:
    import pytest
    args = _fixture(tmp_path, n=1)
    for provider in ("openai", "groq", "github"):
        monkeypatch.setattr(run_eval.settings, "llm_provider", provider)
        with pytest.raises(SystemExit, match="PhysioNet DUA"):
            run_eval.Runner(args)
    assert not Path(args.out).exists()  # refused before writing anything


def test_prompts_carry_no_mimic_identifiers(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(run_eval.settings, "llm_provider", "mock")
    seen: list[str] = []
    real = run_eval.run_arm

    def spy(cfg, llm, ctx, **kw):
        seen.append(ctx.to_prompt_block())
        return real(cfg, llm, ctx, **kw)

    monkeypatch.setattr(run_eval, "run_arm", spy)
    args = _fixture(tmp_path, n=1)
    args.arms = ["B0"]
    run_eval.Runner(args).run()
    assert seen and "100" not in seen[0].split("\n")[0]  # stay_id 100 absent from header
    assert seen[0].startswith("PATIENT case")
