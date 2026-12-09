# AI-Rewrite Support Kit — Turnitin-flagged passages in the W-paper

**Purpose.** Turnitin's AI-writing detector flags 22% of the paper (identical result on both
runs: trn:oid:::1:3637953190 and trn:oid:::3618:150233983 — same prose, same 13 segments).
The author has chosen to rewrite the flagged passages **in his own words**. This kit lists,
for each flagged passage: where it lives, what it argues, and every claim / number /
citation key that MUST survive the rewrite. Claude verifies rewrites against this kit and
rebuilds the outputs; **Claude writes none of the replacement prose** — that is what makes
the score change real and keeps the manuscript's AI-Assistance Disclosure accurate.

## Ground rules (read before writing)

1. **Write from the meaning, not from the old sentence.** Read the "argues" line, look away
   from the original text, and write the point as you would say it in the viva. Synonym-
   swapping the existing sentences is detector-evasion (banned by `.ai/RULES.md` R5.1) and
   does not work anyway.
2. **Every citation key must reappear**, attached to the same claim it supports now. Keys are
   listed per passage. Keep the `[key]` / `[key; key]` bracket form.
3. **Numbers are untouchable.** Every number listed under "must survive" appears exactly
   as-is (they are verified pilot/source values; changing one is a D6-class defect).
4. US spelling. IEEE tone. No new claims — if you feel a passage needs a new fact, flag it
   instead of adding it.
5. Rewrite in the `paper/0X_*.md` sources (or send text to be placed verbatim). After each
   batch, hand back for verification + rebuild (`md2tex.py`, `md2docx.py`).

**Total flagged: ~1,250 words across 14 passages.** Biggest wins first: passages 4, 3, 8, 9
(~520 words) cover almost half the flagged volume.

---

## Passage 1 — §1 roadmap sentence *(~30 words)*
- **Where:** `paper/01_Introduction.md:63–64`
- **Argues:** signposts the paper's structure (related work → framework/evaluation design →
  implications → pilot).
- **Must survive:** the section mapping — Section 2 related work, Section 3 framework +
  evaluation design, Section 4 implications/limitations, Section 5 pilot study. No keys.

## Passage 2 — §2 framing paragraph *(~55 words)*
- **Where:** `paper/02_Related_Work.md:3–6`
- **Argues:** the review is organized by four questions (how agents are built; what medical
  agents do; what retrieval is grounded in; how trust would be established) because reading
  by question rather than by system exposes the gap.
- **Must survive:** all four questions, and the point that this organization is what makes
  the unoccupied territory visible. No keys.

## Passage 3 — §2.1 "three waves" *(~110 words)*
- **Where:** `paper/02_Related_Work.md:10–18` (highlight ends at "...standard operating
  procedures [hong2024metagpt].")
- **Argues:** agent infrastructure matured in three waves — single-agent competencies, then
  multi-agent coordination (differing in where coordination logic lives), then consolidation.
- **Must survive (claims → keys):**
  - reasoning interleaved with action → `yao2023react`
  - tool use acquired without hand-labeled supervision → `schick2023toolformer`
  - surveys couple these with memory/planning/self-reflection into a general architecture →
    `wang2024survey; shinn2023reflexion`
  - coordination in conversation itself → `wu2024autogen`; in assigned social roles →
    `li2023camel`; in codified standard operating procedures → `hong2024metagpt`
- **Note:** the unhighlighted remainder of the paragraph (taxonomy/blueprint/memory/protocol
  consolidation sentences) stays as-is.

## Passage 4 — §2.2 generational split *(~160 words)*
- **Where:** `paper/02_Related_Work.md:36–50` (highlight starts at "In the first, capability
  is parametric"; the paragraph's opening sentence is NOT flagged).
- **Argues:** generation 1 = capability inside the model (parametric); generation 2 =
  capability externalized into structure, and *what* is externalized (deliberation, record
  access, computation, interaction policy) is what differentiates systems.
- **Must survive (claims → keys):**
  - encode clinical knowledge → `singhal2023clinical`; expert-level exam answering →
    `singhal2025medpalm2`; extend across modalities → `tu2024generalist`; open weights →
    `toma2023clinicalcamel`
  - externalize deliberation (role-played panels / simulated clinical environments) →
    `tang2024medagents; li2024agenthospital; schmidgall2024agentclinic`
  - externalize record access (executable queries over EHR tables) → `shi2024ehragent`
  - externalize computation (validated tools instead of generation) →
    `gao2025txagent; liu2025riskagent; fallahpour2025medrax`
  - externalize interaction policy (learning when to ask) → `feng2025doctoragent`; multi-visit
    management and multimodal dialogue → `palepu2025disease; saab2025multimodal`

## Passage 5 — §2.2 closing synthesis *(~70 words)*
- **Where:** `paper/02_Related_Work.md:52–55` (first four lines of the paragraph; the
  "broadest survey" sentence with `wang2025baymax` is NOT flagged)
- **Argues:** the unstated shared assumption of all these systems: the patient exists only
  for the duration of a prompt — state is rebuilt each step; none carries an evidence-linked
  model of one real patient through an admission.
- **Must survive:** that argument, exactly; the parenthetical range of externalized things
  (deliberation, queries, tools, dialogue policy) can be rephrased. No keys in the flagged span.

## Passage 6 — §2.4 regulatory convergence *(~85 words)*
- **Where:** `paper/02_Related_Work.md:114–120`
- **Argues:** regulation and human-factors evidence converge on the same worry: models
  already emit medical-device-like output; proposed governance ("unconfined non-deterministic
  clinical software" — keep the quotation marks) prescribes guardrails/moderation/
  inspectability; and clinician–LLM collaboration evidence is statistically fragile.
- **Must survive (claims → keys):** device-criteria output → `weissman2025unregulated`;
  UNDCS governance → `tan2026undcs`; fragile collaboration gains + non-trivial error rates →
  `wang2026collaboration`.

## Passage 7 — §2 closing synthesis *(~60 words)*
- **Where:** `paper/02_Related_Work.md:122–127`
- **Argues:** each literature names a requirement (grounded recommendations, calibrated
  confidence, inspectable trails, structured oversight) but none reports a system where all
  are implemented AND measured together on de-identified real records — that measurement is
  the paper's contribution.
- **Must survive:** the four named requirements; the hedge "to the best of our knowledge";
  the claim that *measurement in combination* (not any single component) is the gap. No keys.

## Passage 8 — §3.1 Design Overview *(~140 words)*
- **Where:** `paper/03_Methodology.md:5–14`
- **Argues:** design-science approach; six layers; dashboard + HITL close the loop;
  cross-cutting trustworthy-AI panel; Figure 1 shows the architecture; Table 1 draws the
  designed/implemented/evaluated boundary so pilot vs. planned evaluation is explicit.
- **Must survive:** key `hevner2004design`; the six layer names (data, memory, reasoning and
  knowledge, agent orchestration, clinical decision, trustworthy AI); the five trustworthy
  panel elements (explainability, audit logs, safety checks, bias monitoring, human
  oversight); references to Figure 1 and Table 1 and the explicit pilot-vs-planned boundary
  (Section 5 vs Section 3.6).

## Passage 9 — §3.2 memory layer *(~110 words)*
- **Where:** `paper/03_Methodology.md:31–39` (highlight ends at "...knowable at decision
  time."; the dual-corpus RAG sentence after it is NOT flagged)
- **Argues:** the patient's longitudinal EHR trajectory is a first-class retrieval corpus
  alongside external knowledge; four stores; construction/management/retrieval operations;
  writes linked to sources; revisions supersede but never erase; retrieval is
  timestamp-aware so the evidence set is limited to what was knowable at decision time.
- **Must survive:** the four stores (short-term working context; long-term patient memory —
  admissions, diagnoses, medications, procedures; vector database over notes and events;
  clinical context memory); key `wu2025memory` on the construction/management/retrieval
  decomposition; the supersede-not-erase property; timestamp-awareness and its rationale.

## Passage 10 — §3.6 metrics (3)–(5) *(~130 words)*
- **Where:** `paper/03_Methodology.md:113–121` (from "Verification-gate effectiveness"
  through "counts as unfaithful")
- **Argues:** defines metric 3 (gate catch rate at a fixed clinician-review budget), metric 4
  (audit-trail faithfulness under human spot audit with a statistically sized sample), and
  the strict binary adjudication rule.
- **Must survive (all exact):** catch rate = fraction of independently-judged-ungrounded
  recommendations the gate blocks, at a **fixed clinician-review budget**; faithfulness =
  fraction of logged references that **both re-resolve AND match the value used**; sample
  sized to bound the estimate within **±5 percentage points at 95% confidence** assuming
  **p = 0.5**, i.e. **≈385 references** or the full trail when smaller; partially-correct
  references (right table, wrong row; superseded value) count as **unfaithful**. This is a
  definition block — precision beats elegance; shorter sentences are fine.

## Passage 11 — §4.5 design consequences *(~110 words)*
- **Where:** `paper/04_Discussion.md`, §4.5, from "Three design consequences follow" to
  "...declines to forward."
- **Argues:** three consequences of the gate's sensitivity floor: (1) evidence window and
  signal threshold are safety parameters that clinical governance, not engineering, must
  set; (2) gate operating points must always be reported with sensitivity alongside
  false-alert suppression so the trade-off is chosen deliberately; (3) suppression must
  never be silent — blocked alerts stay visible and overridable in a dedicated queue; the
  gate defers rather than replaces clinical judgment.
- **Must survive:** all three consequences with their exact logic. No keys in the span.

## Passage 12 — §5.2 gate + trail sentences *(~75 words)*
- **Where:** `paper/05_Pilot_Study.md:34–39` (from "The verification gate passed an alert
  only when" to "...against the raw tables.")
- **Argues:** the pilot gate's decision rule and how trail faithfulness was measured.
- **Must survive (exact):** pass condition = at least *m* distinct deterioration-relevant
  signals within the **six hours** preceding the decision; the full signal list —
  tachycardia, hypotension, tachypnea, hypoxemia, temperature derangement, elevated lactate,
  leukocytosis or leukopenia, rising creatinine or bilirubin, thrombocytopenia (the list
  itself can stay verbatim — it is clinical enumeration, not prose); every gate decision
  logged evidence references; faithfulness measured by re-resolving each reference against
  the raw tables.

## Passage 13 — §5.3 timeline results *(~45 words)*
- **Where:** `paper/05_Pilot_Study.md:43–45`
- **Argues:** timeline construction is fast and longitudinal context exists even in a small
  cohort.
- **Must survive (exact numbers):** all **140** stays; **2.9 s** total; median **438** events
  per stay; **IQR 236–798**; **43%** of stays with ≥1 prior admission — and the inference
  that longitudinal context exists to retrieve even in a small cohort.

## Passage 14 — §5.3 operating-curve sentence *(~65 words)*
- **Where:** `paper/05_Pilot_Study.md:59–62` (from "As the required number" to
  "...retaining 43% of true ones.")
- **Argues:** the gate's operating curve and the chosen operating point.
- **Must survive (exact numbers):** m from **1 to 6**; false-alert pass rate **0.90 → 0.05**;
  true-alert pass rate **0.57 → 0.14**; at **m = 4**: blocks **86%** of false alerts,
  retains **43%** of true alerts.

---

## After you rewrite

Hand back the edited files (or the text per passage). Verification then runs: claims/numbers/
keys checked against this kit; `python paper/tools/md2tex.py` + `md2docx.py` rebuilt; 59
citations resolving; pilot figures byte-identical; `REVISION_REPORT.md` addendum records the
author-rewrite pass. Then resubmit the fresh docx through the supervisor's Turnitin channel —
and request the **similarity report** at the same time.
