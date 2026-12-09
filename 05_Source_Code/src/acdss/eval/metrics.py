"""Chapter 4 metrics from run outputs — aggregates only (safe to commit).

Computes, per arm and per task (T1 mortality, T2 prolonged ICU stay, T3 sepsis,
T4 30-day ICU readmission): AUROC, AUPRC, Brier, ECE (5 equal-width bins; n=100),
percentile-bootstrap 95% CIs (1000 resamples, seed 42), and paired-bootstrap
AUROC differences between the pre-registered contrasts. CLIN is a logistic
regression trained on the cohort's train split from the same 24 h snapshot.

Deliberate deviations from Evaluation_Metrics.md, recorded in the output:
  * paired bootstrap replaces DeLong for AUROC differences;
  * T5 (top-k on discharge diagnoses), T6 (safety rubric), RAGAS-style
    faithfulness and clinician Likert are NOT computed here — they need a
    matching rubric / judge / clinicians and are reported as not run (R2).

Run:  python -m acdss.eval.metrics --runs <dir> --manifest <csv> --timelines <pkl> --out <dir>
"""

from __future__ import annotations

import argparse
import json
import pickle
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

TASKS = {"T1": ("mortality", "mortality"), "T2": ("prolonged_los", "prolonged_los"),
         "T3": ("sepsis", "sepsis3"), "T4": ("icu_readmit_30d", "icu_readmit_30d")}
ARMS = ["B0", "B1", "B2", "B3", "A1", "A2", "A4"]
CONTRASTS = [("B1", "B0"), ("B2", "B1"), ("B3", "B2"), ("B3", "CLIN"), ("B3", "A2")]
VITALS = ["heart_rate", "sbp_ni", "resp_rate", "spo2", "temp_c", "map_arterial"]
LABS = ["lactate", "creatinine", "wbc", "bilirubin_total", "platelets"]
BINS, BOOT = 5, 1000


def ece(y: np.ndarray, p: np.ndarray) -> float:
    edges = np.linspace(0, 1, BINS + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, BINS - 1)
    return float(sum(abs(y[idx == b].mean() - p[idx == b].mean()) * (idx == b).sum()
                     for b in range(BINS) if (idx == b).any()) / len(y))


def point(y: np.ndarray, p: np.ndarray) -> dict:
    out = {"n": int(len(y)), "positives": int(y.sum()), "prevalence": round(float(y.mean()), 3)}
    if 0 < y.sum() < len(y):
        out.update(auroc=round(float(roc_auc_score(y, p)), 3),
                   auprc=round(float(average_precision_score(y, p)), 3))
    out.update(brier=round(float(brier_score_loss(y, p)), 4), ece=round(ece(y, p), 3))
    return out


def boot_auroc(y: np.ndarray, p: np.ndarray, q: np.ndarray | None = None) -> list[float] | None:
    """95% percentile CI for AUROC(p), or for AUROC(p) - AUROC(q) when q is given."""
    rng = np.random.RandomState(42)
    vals = []
    for _ in range(BOOT):
        i = rng.randint(0, len(y), len(y))
        if 0 < y[i].sum() < len(i):
            d = roc_auc_score(y[i], p[i])
            vals.append(d - roc_auc_score(y[i], q[i]) if q is not None else d)
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)] if vals else None


def snapshot_features(tl, hours: float = 24.0) -> dict:
    at = tl.intime + pd.Timedelta(hours=hours)
    ev = tl.events[(tl.events.t <= at) & tl.events.value.notna()]
    row = {"age": tl.anchor_age, "male": float(tl.gender == "M")}
    for lab in VITALS + LABS:
        v = ev[ev.label == lab].sort_values("t").value
        row[lab] = float(v.iloc[-1]) if len(v) else np.nan
    return row


def clin_predictions(manifest: pd.DataFrame, timelines: dict) -> dict[str, pd.Series]:
    feats = pd.DataFrame({int(s): snapshot_features(timelines[int(s)]) for s in manifest.stay_id}).T
    train = manifest[manifest.split == "train"].stay_id.astype(int)
    test = manifest[manifest.split == "test"].stay_id.astype(int)
    med = feats.loc[train].median()
    x = feats.fillna(med).fillna(0.0)
    sc = StandardScaler().fit(x.loc[train])
    preds = {}
    for task, (_, col) in TASKS.items():
        y = manifest.set_index("stay_id").loc[train, col].astype(int)
        model = LogisticRegression(max_iter=1000).fit(sc.transform(x.loc[train]), y)
        preds[task] = pd.Series(model.predict_proba(sc.transform(x.loc[test]))[:, 1], index=test)
    return preds


def load_arm(runs: Path, arm: str) -> tuple[dict[int, dict], int, list[dict]]:
    """(stay_id -> scores, n_failed, ok rows). A1 is B3 with the gate ignored."""
    src = runs / ("B3.jsonl" if arm == "A1" else f"{arm}.jsonl")
    rows = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines()] if src.exists() else []
    if arm == "A4":  # B3 outputs, with short-circuited stays replaced by their flat re-run
        base = {r["stay_id"]: r for r in (json.loads(x) for x in
                (runs / "B3.jsonl").read_text(encoding="utf-8").splitlines())} if (runs / "B3.jsonl").exists() else {}
        base.update({r["stay_id"]: r for r in rows})
        rows = list(base.values())
    ok = [r for r in rows if r["ok"]]
    return ({r["stay_id"]: r["result"]["scores"] for r in ok if r["result"]["scores"]},
            len(rows) - len(ok), ok)


def run_stats(ok: list[dict]) -> dict:
    if not ok:
        return {}
    res = [r["result"] for r in ok]
    return {
        "cases": len(ok),
        "mean_input_tokens": round(float(np.mean([x["input_tokens"] for x in res]))),
        "mean_output_tokens": round(float(np.mean([x["output_tokens"] for x in res]))),
        "mean_cost_usd": round(float(np.mean([r["cost_usd"] for r in ok])), 5),
        "mean_wall_s": round(float(np.mean([r["wall_s"] for r in ok])), 1),
        "short_circuited": int(sum(x["short_circuited"] for x in res)),
        "audit_trail_complete": (round(float(np.mean([
            bool(x["raw"].get("envelopes")) and all(
                e["trace_id"] and e["finished_utc"] for e in x["raw"]["envelopes"])
            for x in res])), 3)),
    }


def gate_stats(ok: list[dict]) -> dict:
    res = [r["result"] for r in ok if r["result"]["verified"] is not None]
    if not res:
        return {}
    viol: dict[str, int] = {}
    for x in res:
        for v in x["violations"]:
            k = "citation" if "citation" in v else "confidence" if "confidence" in v else \
                "ungrounded" if "ungrounded" in v else "consistency"
            viol[k] = viol.get(k, 0) + 1
    return {"gated_cases": len(res), "passed": int(sum(x["verified"] for x in res)),
            "blocked": int(sum(not x["verified"] for x in res)), "violations_by_kind": viol,
            "note": "block rate, NOT an unsafe-recommendation rate (T6 rubric not run)"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--timelines", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    runs = Path(a.runs)
    man = pd.read_csv(a.manifest)
    test = man[man.split == "test"].set_index("stay_id")
    timelines = pickle.load(open(a.timelines, "rb"))
    clin = clin_predictions(man, timelines)
    meta = json.loads((runs / "run_meta.json").read_text()) if (runs / "run_meta.json").exists() else {}

    preds: dict[str, dict[str, pd.Series]] = {"CLIN": clin}
    out: dict = {"computed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "run_meta": meta, "bins_ece": BINS, "bootstrap": {"resamples": BOOT, "seed": 42},
                 "arms": {}, "tasks": {}, "contrasts": {}, "deviations": [
                     "paired bootstrap used instead of DeLong for AUROC differences",
                     "T5, T6, RAGAS-style faithfulness and clinician Likert not computed (need rubric/judge/clinicians)",
                     "CLIN-SOFA not computed",
                     "A3 not exercised (identical to B3; no persistent memory in prototype)"]}
    for arm in ARMS:
        scores, failed, ok = load_arm(runs, arm)
        if not scores:
            continue
        preds[arm] = {t: pd.Series({s: v[k] for s, v in scores.items() if k in v and s in test.index})
                      for t, (k, _) in TASKS.items()}
        out["arms"][arm] = {"failed_cases": failed, **run_stats(ok),
                            **({"gate": gate_stats(ok)} if arm == "B3" else {})}

    for t, (_, col) in TASKS.items():
        out["tasks"][t] = {}
        for arm, pr in preds.items():
            p = pr[t]
            if len(p) < 2:
                continue
            y = test.loc[p.index, col].astype(int).to_numpy()
            r = point(y, p.to_numpy())
            if "auroc" in r:
                r["auroc_ci95"] = boot_auroc(y, p.to_numpy())
            out["tasks"][t][arm] = r
        for x, base in CONTRASTS:
            if x in preds and base in preds:
                common = preds[x][t].index.intersection(preds[base][t].index)
                y = test.loc[common, col].astype(int).to_numpy()
                if len(common) > 1 and 0 < y.sum() < len(y):
                    px, pb = preds[x][t].loc[common].to_numpy(), preds[base][t].loc[common].to_numpy()
                    out["contrasts"].setdefault(t, {})[f"{x}-{base}"] = {
                        "n": int(len(common)),
                        "delta_auroc": round(float(roc_auc_score(y, px) - roc_auc_score(y, pb)), 3),
                        "ci95": boot_auroc(y, px, pb)}
    dest = Path(a.out)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "metrics.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["tasks"], indent=2))


if __name__ == "__main__":
    main()
