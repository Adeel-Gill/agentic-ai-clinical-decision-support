"""Sepsis-3 labeling for the evaluation cohort (H3 Phase B).

Implements the Cohort_Definition spec: sepsis = suspected infection + acute
SOFA rise of >= 2 points, onset time recorded [singer2016sepsis3], SOFA as
originally defined [vincent1996sofa], following the published Sepsis-3
operationalization (Seymour et al.):

* **Suspected infection** pairs an antibiotic order with a culture: antibiotic
  first -> culture within 24 h; culture first -> antibiotic within 72 h.
  Suspicion time = the earlier of the pair; the earliest qualifying suspicion
  inside [ICU intime - 48 h, outtime] is used.
* **SOFA window** = [suspicion - 48 h, suspicion + 24 h], clipped to the stay.
  Baseline SOFA is assumed 0 (the operationalization's primary case), so the
  acute-rise criterion reduces to window SOFA >= 2. Each component is scored
  on its worst value in the window; onset is recorded at the suspicion time.

Documented operational choices (also emitted into cohort_summary.json):
* antibiotics identified by the name list below (systemic antibacterials);
* respiration uses PaO2/FiO2 with each pO2 paired to the latest charted FiO2
  in the prior 4 h (room-air 0.21 when none), ventilation status not required
  for the 3-4 bands (may over-score);
* cardiovascular uses MAP plus the four original SOFA pressors
  (norepinephrine/epinephrine/dopamine/dobutamine); a missing rate scores the
  mid band; renal uses creatinine only (urine output omitted, under-scores).

Usage::

    python -m acdss.cohort.sepsis3 --data C:/data/mimic-iv
        --manifest C:/data/mimic-iv/cohort/cohort_manifest.csv
        --summary <repo>/06_Experiments/cohort
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone

import pandas as pd

CORE = "mimiciv-3.1"

LAB_PO2, LAB_PLT, LAB_BILI, LAB_CREAT = 50821, 51265, 50885, 50912
CE_FIO2, CE_MAP_ART, CE_MAP_NI = 223835, 220052, 220181
CE_GCS = (220739, 223900, 223901)  # eye, verbal, motor
PRESSORS = {221906: "norepinephrine", 221289: "epinephrine",
            221662: "dopamine", 221653: "dobutamine"}

ABX = ("vancomycin piperacillin tazobactam zosyn cefepime ceftriaxone ceftazidime "
       "cefazolin ceftaroline cefpodoxime cephalexin meropenem imipenem ertapenem "
       "levofloxacin ciprofloxacin moxifloxacin metronidazole azithromycin "
       "erythromycin clindamycin ampicillin sulbactam unasyn amoxicillin nafcillin "
       "oxacillin dicloxacillin penicillin gentamicin tobramycin amikacin linezolid "
       "daptomycin doxycycline minocycline tigecycline trimethoprim sulfamethoxazole "
       "bactrim aztreonam rifampin colistin polymyxin").split()

ABX_AFTER_CULTURE_H = 72
CULTURE_AFTER_ABX_H = 24
WINDOW_BEFORE_H, WINDOW_AFTER_H = 48, 24


# --------------------------------------------------------------------------
# Pure scoring functions (unit-tested)
# --------------------------------------------------------------------------
def suspicion_time(abx_times: list, culture_times: list) -> pd.Timestamp | None:
    """Earliest Seymour-qualifying suspicion time, or None."""
    best = None
    for a in abx_times:
        for c in culture_times:
            if (c <= a <= c + pd.Timedelta(hours=ABX_AFTER_CULTURE_H)) or \
               (a <= c <= a + pd.Timedelta(hours=CULTURE_AFTER_ABX_H)):
                t = min(a, c)
                best = t if best is None or t < best else best
    return best


def score_resp(pf_ratio: float) -> int:
    if pf_ratio < 100: return 4
    if pf_ratio < 200: return 3
    if pf_ratio < 300: return 2
    if pf_ratio < 400: return 1
    return 0


def score_coag(platelets_min: float) -> int:
    if platelets_min < 20: return 4
    if platelets_min < 50: return 3
    if platelets_min < 100: return 2
    if platelets_min < 150: return 1
    return 0


def score_liver(bili_max: float) -> int:
    if bili_max >= 12.0: return 4
    if bili_max >= 6.0: return 3
    if bili_max >= 2.0: return 2
    if bili_max >= 1.2: return 1
    return 0


def score_cns(gcs_min: float) -> int:
    if gcs_min < 6: return 4
    if gcs_min <= 9: return 3
    if gcs_min <= 12: return 2
    if gcs_min <= 14: return 1
    return 0


def score_renal(creat_max: float) -> int:
    if creat_max >= 5.0: return 4
    if creat_max >= 3.5: return 3
    if creat_max >= 2.0: return 2
    if creat_max >= 1.2: return 1
    return 0


def score_cardio(map_min: float | None, pressors: list[tuple[str, float | None]]) -> int:
    """pressors: (name, rate mcg/kg/min or None). Original four agents only."""
    score = 0
    if map_min is not None and map_min < 70:
        score = 1
    for name, rate in pressors:
        if name == "dobutamine":
            score = max(score, 2)
        elif name == "dopamine":
            if rate is None: score = max(score, 2)
            elif rate > 15: score = max(score, 4)
            elif rate > 5: score = max(score, 3)
            else: score = max(score, 2)
        else:  # norepinephrine / epinephrine
            if rate is None: score = max(score, 3)
            elif rate > 0.1: score = max(score, 4)
            else: score = max(score, 3)
    return score


def pair_pf_ratios(po2: pd.DataFrame, fio2: pd.DataFrame) -> float | None:
    """Worst PaO2/FiO2 in window: each pO2 paired with the latest FiO2 charted
    in the prior 4 h, else room air (0.21). FiO2 charted as % is converted."""
    if po2.empty:
        return None
    worst = None
    f = fio2.sort_values("charttime")
    for _, row in po2.iterrows():
        recent = f[(f.charttime <= row.charttime) &
                   (f.charttime >= row.charttime - pd.Timedelta(hours=4))]
        frac = 0.21
        if not recent.empty:
            v = float(recent.valuenum.iloc[-1])
            frac = v / 100.0 if v > 1.0 else v
        if frac <= 0:
            continue
        r = float(row.valuenum) / frac
        worst = r if worst is None or r < worst else worst
    return worst


def gcs_totals(gcs: pd.DataFrame) -> float | None:
    """Min total GCS over charttimes where all three components are present."""
    if gcs.empty:
        return None
    pivot = gcs.pivot_table(index="charttime", columns="itemid",
                            values="valuenum", aggfunc="min").reindex(
                                columns=list(CE_GCS))
    complete = pivot.dropna(subset=list(CE_GCS))
    if complete.empty:
        return None
    return float(complete[list(CE_GCS)].sum(axis=1).min())


# --------------------------------------------------------------------------
# Chunked, cohort-filtered table scans
# --------------------------------------------------------------------------
def scan(path: str, usecols: list, id_col: str, ids: set, itemids: set | None = None,
         chunksize: int = 2_000_000, parse_dates: list | None = None) -> pd.DataFrame:
    parts = []
    for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize):
        sub = chunk[chunk[id_col].isin(ids)]
        if itemids is not None:
            sub = sub[sub.itemid.isin(itemids)]
        if not sub.empty:
            parts.append(sub)
    out = pd.concat(parts) if parts else pd.DataFrame(columns=usecols)
    for col in (parse_dates or []):
        out[col] = pd.to_datetime(out[col])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Sepsis-3 labeling (H3 Phase B)")
    ap.add_argument("--data", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--summary", required=True)
    args = ap.parse_args()

    if "agentic-ai-clinical-decision-support" in os.path.abspath(args.manifest):
        raise SystemExit("REFUSING: manifest must live outside the repository (R8).")

    t0 = time.time()
    core = os.path.join(args.data, CORE)
    m = pd.read_csv(args.manifest, parse_dates=["intime", "outtime"])
    hadm = set(m.hadm_id.astype("int64"))
    stays = set(m.stay_id.astype("int64"))
    print(f"cohort: {len(m)} stays", flush=True)

    rx = scan(os.path.join(core, "hosp", "prescriptions.csv.gz"),
              ["hadm_id", "starttime", "drug"], "hadm_id", hadm,
              parse_dates=["starttime"])
    rx = rx[rx.drug.str.lower().str.contains("|".join(ABX), na=False)]
    print(f"[{time.time()-t0:5.0f}s] antibiotic orders: {len(rx)}", flush=True)

    micro = scan(os.path.join(core, "hosp", "microbiologyevents.csv.gz"),
                 ["hadm_id", "charttime", "chartdate"], "hadm_id", hadm)
    micro["ctime"] = pd.to_datetime(micro.charttime.fillna(micro.chartdate))
    print(f"[{time.time()-t0:5.0f}s] culture events: {len(micro)}", flush=True)

    labs = scan(os.path.join(core, "hosp", "labevents.csv.gz"),
                ["hadm_id", "itemid", "charttime", "valuenum"], "hadm_id", hadm,
                itemids={LAB_PO2, LAB_PLT, LAB_BILI, LAB_CREAT},
                parse_dates=["charttime"])
    print(f"[{time.time()-t0:5.0f}s] lab rows: {len(labs)}", flush=True)

    ce = scan(os.path.join(core, "icu", "chartevents.csv.gz"),
              ["stay_id", "itemid", "charttime", "valuenum"], "stay_id", stays,
              itemids={CE_FIO2, CE_MAP_ART, CE_MAP_NI, *CE_GCS},
              chunksize=5_000_000, parse_dates=["charttime"])
    print(f"[{time.time()-t0:5.0f}s] chart rows: {len(ce)}", flush=True)

    iv = scan(os.path.join(core, "icu", "inputevents.csv.gz"),
              ["stay_id", "itemid", "starttime", "endtime", "rate", "rateuom"],
              "stay_id", stays, itemids=set(PRESSORS),
              parse_dates=["starttime", "endtime"])
    print(f"[{time.time()-t0:5.0f}s] pressor rows: {len(iv)}", flush=True)

    results = []
    for row in m.itertuples():
        h, sid = row.hadm_id, row.stay_id
        lo = row.intime - pd.Timedelta(hours=WINDOW_BEFORE_H)
        susp = suspicion_time(
            sorted(rx[(rx.hadm_id == h) & (rx.starttime >= lo) &
                      (rx.starttime <= row.outtime)].starttime),
            sorted(micro[(micro.hadm_id == h) & (micro.ctime >= lo) &
                         (micro.ctime <= row.outtime)].ctime.dropna()))
        if susp is None:
            results.append((0, "", ""))
            continue
        w0 = max(susp - pd.Timedelta(hours=WINDOW_BEFORE_H), lo)
        w1 = min(susp + pd.Timedelta(hours=WINDOW_AFTER_H), row.outtime)

        L = labs[(labs.hadm_id == h) & (labs.charttime >= w0) & (labs.charttime <= w1)]
        C = ce[(ce.stay_id == sid) & (ce.charttime >= w0) & (ce.charttime <= w1)]
        V = iv[(iv.stay_id == sid) & (iv.starttime <= w1) &
               (iv.endtime.fillna(iv.starttime) >= w0)]

        def lab_vals(iid):
            v = L[L.itemid == iid].valuenum.dropna()
            return v

        pf = pair_pf_ratios(
            L[L.itemid == LAB_PO2].dropna(subset=["valuenum"]),
            C[C.itemid == CE_FIO2].dropna(subset=["valuenum"]))
        plt_v, bili_v, cr_v = lab_vals(LAB_PLT), lab_vals(LAB_BILI), lab_vals(LAB_CREAT)
        maps = C[C.itemid.isin({CE_MAP_ART, CE_MAP_NI})].valuenum.dropna()
        pressor_list = [(PRESSORS[int(r.itemid)],
                         float(r.rate) if pd.notna(r.rate) and
                         isinstance(r.rateuom, str) and "kg/min" in r.rateuom else None)
                        for r in V.itertuples()]

        sofa = ((score_resp(pf) if pf is not None else 0)
                + (score_coag(plt_v.min()) if len(plt_v) else 0)
                + (score_liver(bili_v.max()) if len(bili_v) else 0)
                + score_cardio(maps.min() if len(maps) else None, pressor_list)
                + (score_cns(gcs_totals(C[C.itemid.isin(CE_GCS)])
                             or 15.0))
                + (score_renal(cr_v.max()) if len(cr_v) else 0))
        positive = int(sofa >= 2)
        results.append((positive, susp.isoformat() if positive else "",
                        susp.isoformat()))

    m["sepsis3"] = [r[0] for r in results]
    m["sepsis3_onset"] = [r[1] for r in results]
    m["suspected_infection_time"] = [r[2] for r in results]
    m.to_csv(args.manifest, index=False)
    sha = hashlib.sha256(open(args.manifest, "rb").read()).hexdigest()

    n_susp = sum(1 for r in results if r[2])
    summary_path = os.path.join(args.summary, "cohort_summary.json")
    summary = json.load(open(summary_path, encoding="utf-8"))
    summary["sepsis3_label"] = {
        "computed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "definition": "suspected infection (abx->culture 24h / culture->abx 72h) + "
                      "window-worst SOFA >= 2 in [susp-48h, susp+24h], baseline 0; "
                      "onset = suspicion time [singer2016sepsis3; vincent1996sofa]",
        "operational_choices": [
            "antibiotic name list in acdss/cohort/sepsis3.py (systemic antibacterials)",
            "PaO2/FiO2 paired within 4h, room-air default, ventilation not required for bands 3-4",
            "cardiovascular: original four pressors; missing rate scores mid band",
            "renal: creatinine only (urine output omitted); missing GCS treated as 15",
        ],
        "suspected_infection_n": n_susp,
        "positives": int(m.sepsis3.sum()),
        "rate": round(float(m.sepsis3.mean()), 4),
    }
    summary["manifest"]["sha256"] = sha
    summary["manifest"]["columns_added"] = ["sepsis3", "sepsis3_onset",
                                            "suspected_infection_time"]
    json.dump(summary, open(summary_path, "w", encoding="utf-8"), indent=2)
    print(json.dumps(summary["sepsis3_label"], indent=2))
    print(f"done in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
