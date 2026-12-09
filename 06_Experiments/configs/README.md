# Evaluation configs (Chapter 4 arms)

One JSON per arm; each is the canonical record of what that arm enables and maps 1:1
onto `acdss.eval.arms.run_arm` flags. The ladder and ablations follow
`../Experimental_Design.md` §Baselines/§Ablations exactly.

| File | Arm | corpus | multi-agent | verification | coordination |
|---|---|---|---|---|---|
| B0.json | single LLM zero-shot | none | no | no | — |
| B1.json | + guideline RAG | guidelines | no | no | — |
| B2.json | MedAgents-style | guidelines | yes | no | flat |
| B3.json | full framework | guidelines + patient timeline | yes | yes | orchestrated |
| A1.json | B3 −verification | guidelines + timeline | yes | **no** | orchestrated |
| A2.json | B3 −timeline RAG | guidelines only | yes | yes | orchestrated |
| A3.json | B3 −memory | guidelines + timeline | yes | yes | orchestrated |
| A4.json | B3 flat coordinator | guidelines + timeline | yes | yes | **flat** |

Honesty notes (R2):

- **A3 is not exercised.** The prototype implements no persistent cross-case memory,
  so A3 would be byte-identical to B3. It is kept as a config so the design table is
  complete, and Chapter 4 reports it as *not exercised in the prototype* — never as a
  measured null result.
- `memory: false` in every config records that same scope fact.
- **A1 and A4 are derived, not re-run, where the design makes the LLM calls identical.**
  The verification gate is deterministic (no LLM), so A1's LLM calls are exactly B3's:
  A1 = B3's logged outputs with the gate bypassed — a perfectly paired pre/post
  comparison. A4 (flat coordinator) differs from B3 only for stays the B3 coordinator
  short-circuits as stable; only those stays are re-run under A4, the rest reuse B3's
  outputs. Both derivations are recorded in each run's `run_meta.json`.
- **Provider and model are pending** (2026-12-09): the first launch used the OpenAI API, which
  the PhysioNet DUA prohibits for credentialed data; the run was stopped and its outputs
  quarantined (`01_Admin/Incident_2026-12-09_DUA.md`). The re-run uses an approved route.
- Every arm runs at the same pinned settings (`model`, `reasoning_effort=low`,
  decision point 24 h after ICU admission, 100-stay test split); per-case outputs live
  outside the repo (R8), aggregates in `../results/main/`.
- **Status: no arm has been run.** This directory holds configuration only; results
  land in `../results/` when runs execute, each stamped with config + model snapshot
  + cohort manifest SHA.

Guideline corpus: `05_Source_Code/data/guidelines/` (Sepsis-3 definitions, SSC 2021
initial management, NEWS2 escalation — each chunk attributed to its source document).
Retrieval is deterministic lexical overlap (`acdss.rag.pipeline`); the dense +
cross-encoder stack remains a documented scale-out stub.
