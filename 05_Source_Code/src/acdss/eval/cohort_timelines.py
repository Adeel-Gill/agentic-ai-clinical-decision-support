"""Cohort timelines from the full MIMIC-IV tables (Chapter 4 evaluation input).

Same event schema as the pilot's demo timelines (so ``record_from_timeline`` and
the pilot retrieval work unchanged), built for the 500 cohort stays. Output is a
pickle OUTSIDE the repository: the events are credentialed patient data (R8).

Run:  python -m acdss.eval.cohort_timelines --data C:\\data\\mimic-iv \\
          --manifest C:\\data\\mimic-iv\\cohort\\cohort_manifest.csv \\
          --out C:\\data\\mimic-iv\\cohort\\timelines.pkl
"""

from __future__ import annotations

import argparse
import os
import pickle
import time

import pandas as pd

from acdss.cohort.sepsis3 import CORE, scan
from acdss.pilot.timeline import LAB_LABELS, VITAL_ITEMS, Timeline

COLS = ["t", "etype", "label", "value", "unit", "abnormal", "source", "source_row"]


def build(data: str, manifest: str) -> dict[int, Timeline]:
    core = os.path.join(data, CORE)
    m = pd.read_csv(manifest, parse_dates=["intime", "outtime"])
    hadm = set(m.hadm_id.astype("int64"))
    stays = set(m.stay_id.astype("int64"))
    subjects = set(m.subject_id.astype("int64"))
    t0 = time.time()

    patients = pd.read_csv(os.path.join(core, "hosp", "patients.csv.gz"),
                           usecols=["subject_id", "gender"]).set_index("subject_id")
    adm = pd.read_csv(os.path.join(core, "hosp", "admissions.csv.gz"),
                      usecols=["subject_id", "hadm_id", "admittime", "dischtime", "admission_type"],
                      parse_dates=["admittime", "dischtime"])
    adm = adm[adm.subject_id.isin(subjects)]

    d_lab = pd.read_csv(os.path.join(core, "hosp", "d_labitems.csv.gz"))
    lab_map = {r.itemid: LAB_LABELS[r.label.lower()] for r in d_lab.itertuples()
               if isinstance(r.label, str) and r.label.lower() in LAB_LABELS}

    vit = scan(os.path.join(core, "icu", "chartevents.csv.gz"),
               ["stay_id", "itemid", "charttime", "valuenum", "valueuom"],
               "stay_id", stays, itemids=set(VITAL_ITEMS), parse_dates=["charttime"])
    vit["label"] = vit.itemid.map(VITAL_ITEMS)
    print(f"[{time.time()-t0:5.0f}s] vital rows: {len(vit)}", flush=True)

    labs = scan(os.path.join(core, "hosp", "labevents.csv.gz"),
                ["hadm_id", "itemid", "charttime", "valuenum", "valueuom", "flag"],
                "hadm_id", hadm, itemids=set(lab_map), parse_dates=["charttime"])
    labs["label"] = labs.itemid.map(lab_map)
    print(f"[{time.time()-t0:5.0f}s] lab rows: {len(labs)}", flush=True)

    rx = scan(os.path.join(core, "hosp", "prescriptions.csv.gz"),
              ["hadm_id", "starttime", "drug"], "hadm_id", hadm, parse_dates=["starttime"])
    print(f"[{time.time()-t0:5.0f}s] prescription rows: {len(rx)}", flush=True)

    out: dict[int, Timeline] = {}
    for s in m.itertuples():
        rows = []
        for r in vit[vit.stay_id == s.stay_id].itertuples():
            rows.append((r.charttime, "vital", r.label, r.valuenum, r.valueuom, None,
                         "icu/chartevents", r.Index))
        for r in labs[labs.hadm_id == s.hadm_id].itertuples():
            rows.append((r.charttime, "lab", r.label, r.valuenum, r.valueuom,
                         (r.flag == "abnormal") if isinstance(r.flag, str) else False,
                         "hosp/labevents", r.Index))
        for r in rx[rx.hadm_id == s.hadm_id].itertuples():
            rows.append((r.starttime, "med", str(r.drug).lower(), None, None, None,
                         "hosp/prescriptions", r.Index))
        this = adm[adm.hadm_id == s.hadm_id].iloc[0]
        prior = adm[(adm.subject_id == s.subject_id) & (adm.dischtime < this.admittime)]
        for r in prior.itertuples():
            rows.append((r.dischtime, "prior_admission", r.admission_type, None, None, None,
                         "hosp/admissions", r.Index))
        ev = pd.DataFrame(rows, columns=COLS).dropna(subset=["t"]).sort_values("t").reset_index(drop=True)
        out[int(s.stay_id)] = Timeline(
            subject_id=int(s.subject_id), hadm_id=int(s.hadm_id), stay_id=int(s.stay_id),
            intime=s.intime, outtime=s.outtime, hospital_expire_flag=int(s.mortality),
            anchor_age=int(s.age_at_intime), gender=str(patients.loc[s.subject_id, "gender"]),
            events=ev)
    print(f"[{time.time()-t0:5.0f}s] built {len(out)} timelines", flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if "agentic-ai-clinical-decision-support" in os.path.abspath(args.out):
        raise SystemExit("REFUSING: timelines hold patient data and must live outside the repository (R8).")
    with open(args.out, "wb") as f:
        pickle.dump(build(args.data, args.manifest), f)
    print("saved", args.out)


if __name__ == "__main__":
    main()
