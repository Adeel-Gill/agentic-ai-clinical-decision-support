# Evaluation Cohort — Aggregate Record (H3)

Extracted **2026-09-10** from credentialed MIMIC-IV v3.1 + MIMIC-IV-Note v2.2 (core tables
SHA256-verified against PhysioNet's manifest) by `acdss.cohort.extract_cohort`, implementing
`03_Dataset/Cohort_Definition.md`. Deterministic: seed 42, target 500.

**R8/DUA invariant:** the manifest (`cohort_manifest.csv`, one row per stay, contains subject
identifiers) lives OUTSIDE this repository at the path recorded in `cohort_summary.json`,
integrity-pinned by its SHA256. This directory holds aggregates only. To regenerate:

```
cd 05_Source_Code/src
python -m acdss.cohort.extract_cohort --data C:/data/mimic-iv --out C:/data/mimic-iv/cohort --summary <repo>/06_Experiments/cohort
```

## Selection funnel (CONSORT-style; full numbers in cohort_summary.json)

| Step | Stays |
|---|---|
| All ICU stays (v3.1) | 94,458 |
| First stay per subject (c2) | 65,366 |
| LOS ≥ 24 h (c3/c8) | 51,838 |
| Adult ≥ 18 (c1/c7 — removes none; adult DB) | 51,838 |
| Has labs (c4) | 51,691 |
| Has charted vitals (c5) | 51,691 |
| Has ≥ 1 note (c6 — the binding criterion) | 40,058 |
| **Sampled cohort** | **500** |

## Cohort (n = 500; splits 300 train / 100 calibration / 100 test, mortality-stratified)

| Label | Positives | Cohort rate | Eligible-pool rate |
|---|---|---|---|
| In-hospital mortality (T1) | 60 | 12.0% | 9.96% |
| Prolonged ICU stay > 7 d (T2) | 68 | 13.6% | 13.1% |
| 30-day ICU readmission (T4) | 66 | 13.2% | 11.8% |
| Sepsis-3 onset (T3) | 262 | 52.4% | — (computed on the cohort only) |

Enrichment was minimal and is recorded: one mortality positive added (59 → 60) to meet the
60-positive floor; cohort rates therefore sit close to population rates and are labeled as
enriched wherever reported. Age median 66 (IQR 53–76); ICU LOS median 2.15 days.

**Phase B complete (2026-12-09):** Sepsis-3 computed by `acdss.cohort.sepsis3`
(suspected infection: abx→culture 24 h / culture→abx 72 h; window-worst SOFA ≥ 2 in
[susp−48 h, susp+24 h], baseline 0; onset = suspicion time) — 315/500 stays with suspected
infection, 262 positives (52.4%). All operational choices are recorded in
`cohort_summary.json`. **Interpretation note:** 52.4% sits at the high end of published ICU
Sepsis-3 prevalence (~30–50% in MIMIC implementations); the suspected-infection→SOFA≥2
conversion (83%) matches Seymour's reported pattern, and the two documented simplifications
that inflate (no ventilation requirement in respiration bands 3–4; missing pressor rate scores
the mid band) and one that deflates (creatinine-only renal) bound the bias. Unlike T1/T2/T4
(~12–14%), T3 is a majority-class label — metrics in Chapter 4 must report prevalence
alongside discrimination.
