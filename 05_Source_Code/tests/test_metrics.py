"""Known-answer tests for the Chapter 4 metric math."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from acdss.eval.metrics import boot_auroc, ece, gate_stats, load_arm, point


def test_perfect_and_inverted_ranking() -> None:
    y = np.array([0, 0, 1, 1])
    assert point(y, np.array([0.1, 0.2, 0.8, 0.9]))["auroc"] == 1.0
    assert point(y, np.array([0.9, 0.8, 0.2, 0.1]))["auroc"] == 0.0


def test_ece_known_values() -> None:
    y = np.array([1, 1, 0, 0])
    assert ece(y, np.array([1.0, 1.0, 0.0, 0.0])) == 0.0          # perfectly calibrated
    assert abs(ece(y, np.array([0.5, 0.5, 0.5, 0.5])) - 0.0) < 1e-9  # mean(y)=0.5=conf
    assert abs(ece(np.array([0, 0, 0, 0]), np.array([0.9] * 4)) - 0.9) < 1e-9


def test_point_is_safe_without_both_classes() -> None:
    r = point(np.array([0, 0, 0]), np.array([0.1, 0.2, 0.3]))
    assert "auroc" not in r and r["positives"] == 0


def test_bootstrap_ci_brackets_a_clear_signal() -> None:
    rng = np.random.RandomState(0)
    y = np.array([0] * 40 + [1] * 20)
    p = np.where(y == 1, rng.uniform(0.4, 1.0, 60), rng.uniform(0.0, 0.6, 60))
    lo, hi = boot_auroc(y, p)
    assert 0.5 < lo <= hi <= 1.0


def _write(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def test_a1_reuses_b3_scores_and_a4_overrides_short_circuited(tmp_path: Path) -> None:
    def row(stay, p, short=False, verified=True):
        return {"arm": "B3", "stay_id": stay, "ok": True, "cost_usd": 0.01, "wall_s": 1.0,
                "result": {"scores": {"mortality": p}, "short_circuited": short,
                           "verified": verified, "violations": [], "input_tokens": 1,
                           "output_tokens": 1, "raw": {}}}
    _write(tmp_path / "B3.jsonl", [row(1, 0.2), row(2, 0.0, short=True)])
    _write(tmp_path / "A4.jsonl", [dict(row(2, 0.7), arm="A4")])
    assert load_arm(tmp_path, "A1")[0] == {1: {"mortality": 0.2}, 2: {"mortality": 0.0}}
    assert load_arm(tmp_path, "A4")[0] == {1: {"mortality": 0.2}, 2: {"mortality": 0.7}}
    g = gate_stats([row(1, 0.2), row(3, 0.1, verified=False)])
    assert g["passed"] == 1 and g["blocked"] == 1
