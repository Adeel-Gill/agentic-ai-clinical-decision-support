"""Extract the bounded evaluation cohort from full MIMIC-IV v3.1.

Implements the inclusion/exclusion criteria, labels, sampling, and splits of
``03_Dataset/Cohort_Definition.md``:

* adult (>= 18 at ICU admission), first ICU stay per patient, LOS >= 24 h;
* must have >= 1 lab row, >= 1 charted vital (the pilot's ``VITAL_ITEMS``),
  and >= 1 clinical note (discharge or radiology) linked to the admission;
* labels: in-hospital mortality, prolonged ICU stay (> 7 days), 30-day ICU
  readmission (later stays consulted as label only). The Sepsis-3 label is
  Phase B (SOFA + suspected-infection module) and is emitted as an explicit
  ``sepsis3 = "PENDING_PHASE_B"`` column so nothing downstream can mistake
  absence for a negative label.
* deterministic sampling toward the target size with recorded enrichment;
  patient-level 60/20/20 train/calibration/test splits.

Data-protection invariants (R8 / PhysioNet DUA):

* The manifest (row-per-stay, contains subject identifiers) is written ONLY
  under the data root, never inside the repository; the script refuses a
  repo-internal ``--out``.
* The ``--summary`` directory (inside the repo) receives aggregate counts,
  prevalences, the selection funnel, and the manifest's SHA256 -- no IDs.

Usage::

    python -m acdss.cohort.extract_cohort --data C:/data/mimic-iv
        --out C:/data/mimic-iv/cohort --summary <repo>/06_Experiments/cohort
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from acdss.pilot.timeline import VITAL_ITEMS

SEED = 42
TARGET = 500          # upper end of the 100-500 design range
MIN_POSITIVES = 60    # per-label enrichment floor; recorded when applied
LOS_MIN_DAYS = 1.0    # criterion 3: >= 24 h
LOS_PROLONGED = 7.0   # label: prolonged ICU stay
READMIT_WINDOW_DAYS = 30

CORE = "mimiciv-3.1"
NOTES = "mimic-iv-note-2.2"
LABELS = ["mortality", "prolonged_los", "icu_readmit_30d"]


# --------------------------------------------------------------------------
# Pure steps (unit-testable)
# --------------------------------------------------------------------------
def first_stays(icustays: pd.DataFrame) -> pd.DataFrame:
    """Earliest ICU stay per subject (criterion 2; tie-broken by stay_id).

    ``drop_duplicates`` keeps the first whole ROW per subject; ``groupby.first``
    would take the first non-null value per column and could mix rows.
    """
    df = icustays.sort_values(["subject_id", "intime", "stay_id"])
    return df.drop_duplicates("subject_id", keep="first").reset_index(drop=True)


def age_at_intime(stays: pd.DataFrame, patients: pd.DataFrame) -> pd.Series:
    """Age at ICU admission via the MIMIC-IV anchor convention."""
    m = stays.merge(patients[["subject_id", "anchor_age", "anchor_year"]],
                    on="subject_id", how="left")
    return (m.anchor_age + (m.intime.dt.year - m.anchor_year)).set_axis(stays.index)


def icu_readmit_30d(index_stays: pd.DataFrame, all_stays: pd.DataFrame) -> pd.Series:
    """1 when any later stay for the subject begins within the window after
    the index outtime. Later stays are label information only, never features
    (Cohort_Definition, leakage rule)."""
    later = all_stays.merge(
        index_stays[["subject_id", "stay_id", "outtime"]].rename(
            columns={"stay_id": "index_stay", "outtime": "index_out"}),
        on="subject_id")
    later = later[later.stay_id != later.index_stay]
    later = later[(later.intime > later.index_out) &
                  (later.intime <= later.index_out +
                   pd.Timedelta(days=READMIT_WINDOW_DAYS))]
    return index_stays.stay_id.isin(set(later.index_stay)).astype(int)


def sample_with_enrichment(pool: pd.DataFrame, target: int,
                           seed: int) -> tuple[pd.DataFrame, dict]:
    """Seeded random sample of ``target`` stays, then top up each rare label
    to MIN_POSITIVES where the pool allows, replacing all-negative rows.
    Enrichment is recorded so reported prevalences are never mistaken for
    population rates (Cohort_Definition, design rationale)."""
    rng = np.random.default_rng(seed)
    if len(pool) <= target:
        return pool.copy().reset_index(drop=True), {"applied": False,
                                                    "reason": "pool <= target"}
    sample = pool.sample(n=target, random_state=seed)
    record: dict = {"applied": False, "floors": {}}
    for label in LABELS:
        have = int(sample[label].sum())
        want = min(MIN_POSITIVES, int(pool[label].sum()))
        if have >= want:
            continue
        extra_pool = pool[(pool[label] == 1) & (~pool.stay_id.isin(sample.stay_id))]
        extra = extra_pool.sample(n=min(want - have, len(extra_pool)),
                                  random_state=int(rng.integers(1 << 31)))
        drop_pool = sample[sample[LABELS].sum(axis=1) == 0]
        drop = drop_pool.sample(n=len(extra),
                                random_state=int(rng.integers(1 << 31)))
        sample = pd.concat([sample[~sample.stay_id.isin(drop.stay_id)], extra])
        record["applied"] = True
        record["floors"][label] = {"before": have,
                                   "after": int(sample[label].sum())}
    return sample.reset_index(drop=True), record


def assign_splits(sample: pd.DataFrame, seed: int) -> pd.Series:
    """Patient-level 60/20/20 train/calibration/test, stratified on mortality."""
    rng = np.random.default_rng(seed)
    split = pd.Series("train", index=sample.index)
    for _, grp in sample.groupby("mortality"):
        idx = grp.index.to_numpy().copy()  # pandas 3 returns read-only; shuffle needs writable
        rng.shuffle(idx)
        n = len(idx)
        n_test = int(round(n * 0.2))
        n_cal = int(round(n * 0.2))
        split.loc[idx[:n_test]] = "test"
        split.loc[idx[n_test:n_test + n_cal]] = "calibration"
    return split


# --------------------------------------------------------------------------
# Presence scans over the big tables (chunked; one pass each)
# --------------------------------------------------------------------------
def hadm_with_rows(path: str, hadm_ids: set,
                   chunksize: int = 2_000_000) -> set:
    targets = np.fromiter(hadm_ids, dtype="int64")
    found: set = set()
    for chunk in pd.read_csv(path, usecols=["hadm_id"], chunksize=chunksize):
        ids = chunk.hadm_id.dropna().astype("int64").unique()
        found.update(np.intersect1d(ids, targets).tolist())
    return found


def stays_with_vitals(path: str, stay_ids: set,
                      chunksize: int = 5_000_000) -> set:
    vital_ids = np.array(sorted(VITAL_ITEMS), dtype="int64")
    targets = np.fromiter(stay_ids, dtype="int64")
    found: set = set()
    for chunk in pd.read_csv(path, usecols=["stay_id", "itemid"],
                             chunksize=chunksize):
        sub = chunk[chunk.itemid.isin(vital_ids)]
        found.update(np.intersect1d(sub.stay_id.unique(), targets).tolist())
    return found


def main() -> None:
    ap = argparse.ArgumentParser(description="Bounded MIMIC-IV cohort extraction (H3)")
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True,
                    help="Manifest dir - MUST be outside the repository")
    ap.add_argument("--summary", required=True,
                    help="Repo dir for the aggregate summary (no identifiers)")
    ap.add_argument("--target", type=int, default=TARGET)
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()

    if "agentic-ai-clinical-decision-support" in os.path.abspath(args.out):
        raise SystemExit("REFUSING: manifest output points inside the repository (R8).")

    core = os.path.join(args.data, CORE)
    note = os.path.join(args.data, NOTES, "note")
    t0 = time.time()
    funnel: list[dict] = []

    def step(name: str, n: int) -> None:
        funnel.append({"step": name, "stays": int(n)})
        print(f"[{time.time() - t0:7.0f}s] {name}: {n}", flush=True)

    icustays = pd.read_csv(os.path.join(core, "icu", "icustays.csv.gz"),
                           parse_dates=["intime", "outtime"])
    patients = pd.read_csv(os.path.join(core, "hosp", "patients.csv.gz"))
    admissions = pd.read_csv(os.path.join(core, "hosp", "admissions.csv.gz"),
                             usecols=["hadm_id", "hospital_expire_flag"])
    step("all ICU stays", len(icustays))

    stays = first_stays(icustays)
    step("first stay per subject (c2)", len(stays))

    stays = stays[stays.los >= LOS_MIN_DAYS].reset_index(drop=True)
    step("LOS >= 24h (c3/c8)", len(stays))

    stays["age_at_intime"] = age_at_intime(stays, patients)
    stays = stays[stays.age_at_intime >= 18].reset_index(drop=True)
    step("adult >= 18 (c1/c7)", len(stays))
    # v3.1 note: ages > 89 appear as anchor_age 91 by design - retained, recorded.

    with_labs = hadm_with_rows(os.path.join(core, "hosp", "labevents.csv.gz"),
                               set(stays.hadm_id.astype("int64")))
    stays = stays[stays.hadm_id.isin(with_labs)].reset_index(drop=True)
    step("has labs (c4)", len(stays))

    with_vitals = stays_with_vitals(os.path.join(core, "icu", "chartevents.csv.gz"),
                                    set(stays.stay_id.astype("int64")))
    stays = stays[stays.stay_id.isin(with_vitals)].reset_index(drop=True)
    step("has charted vitals (c5)", len(stays))

    hadm = set(stays.hadm_id.astype("int64"))
    with_notes = (hadm_with_rows(os.path.join(note, "discharge.csv.gz"), hadm) |
                  hadm_with_rows(os.path.join(note, "radiology.csv.gz"), hadm))
    stays = stays[stays.hadm_id.isin(with_notes)].reset_index(drop=True)
    step("has >= 1 note (c6)", len(stays))

    stays = stays.merge(admissions, on="hadm_id", how="left")
    stays["mortality"] = stays.hospital_expire_flag.fillna(0).astype(int)
    stays["prolonged_los"] = (stays.los > LOS_PROLONGED).astype(int)
    stays["icu_readmit_30d"] = icu_readmit_30d(stays, icustays)
    step("eligible pool (labeled)", len(stays))

    sample, enrichment = sample_with_enrichment(stays, args.target, args.seed)
    sample["split"] = assign_splits(sample, args.seed)
    sample["sepsis3"] = "PENDING_PHASE_B"
    step("sampled cohort", len(sample))

    os.makedirs(args.out, exist_ok=True)
    cols = ["subject_id", "hadm_id", "stay_id", "intime", "outtime", "los",
            "age_at_intime", "mortality", "prolonged_los", "icu_readmit_30d",
            "sepsis3", "split"]
    manifest_path = os.path.join(args.out, "cohort_manifest.csv")
    sample[cols].to_csv(manifest_path, index=False)
    sha = hashlib.sha256(open(manifest_path, "rb").read()).hexdigest()

    def prev(df: pd.DataFrame) -> dict:
        return {l: {"n": int(df[l].sum()), "rate": round(float(df[l].mean()), 4)}
                for l in LABELS}

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": ("MIMIC-IV v3.1 + MIMIC-IV-Note v2.2 (PhysioNet, credentialed; "
                    "core tables SHA256-verified 2026-09-10)"),
        "spec": "03_Dataset/Cohort_Definition.md",
        "seed": args.seed,
        "target": args.target,
        "selection_funnel": funnel,
        "eligible_pool_prevalence": prev(stays),
        "cohort_prevalence": prev(sample),
        "enrichment": enrichment,
        "splits": sample.split.value_counts().to_dict(),
        "age_summary": {
            "median": float(sample.age_at_intime.median()),
            "iqr": [float(sample.age_at_intime.quantile(q)) for q in (0.25, 0.75)],
        },
        "los_days_median": float(sample.los.median()),
        "sepsis3_label": ("PENDING_PHASE_B (SOFA + suspected-infection module "
                          "not yet implemented; column is an explicit marker)"),
        "manifest": {"path_outside_repo": manifest_path, "sha256": sha,
                     "rows": int(len(sample))},
        "dua_note": ("Manifest contains subject identifiers and stays outside "
                     "the repository (R8)."),
    }
    os.makedirs(args.summary, exist_ok=True)
    with open(os.path.join(args.summary, "cohort_summary.json"), "w",
              encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    print(f"done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
