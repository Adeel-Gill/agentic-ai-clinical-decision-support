# Rewrite Quizzes — Passages 3–14

**How to use this:** answer the questions under each passage in short phrases or rough
sentences — fragments are fine, imperfect English is fine, answer in any order, take as many
sittings as you need. Send answers back (all at once or per passage). Your phrases get
assembled with connectors only, shown to you for approval, then placed. **Citations are my
bookkeeping — I re-attach the right keys to your phrases; you never need to mention them.**
Numbers marked 🔒 must appear exactly as printed — say the words around them your way.

Progress: Passages 1–2 ✅ done. This document covers the remaining 12 (~1,100 words).

---

## Passage 3 — §2.1, how agent research grew (~110 words)

1. Research on single agents came first. What did that first stage give an agent the
   ability to do (overall)?
2. ReAct's idea in your words — thinking and doing, mixed how?
3. Toolformer's idea — what was special about how it learned tools?
4. Surveys said a complete agent needs three ingredients — name them your way.
5. The second stage stopped asking about one agent and started asking about what?
6. Different systems answered "who runs the team?" three ways — one short phrase each:
   - AutoGen's way (coordination through…?)
   - CAMEL's way (each agent gets a…?)
   - MetaGPT's way (the team follows…?)

## Passage 4 — §2.2, the two generations of medical LLMs (~160 words)

1. Generation 1: where did the ability live? (inside what?)
2. What could those first-generation models do? Four things, your words: memorize medical
   knowledge / pass expert exams / handle more than text / run as open weights.
3. Generation 2: what changed — where did the ability move to?
4. The four kinds of "outside structure," one phrase each, your words:
   - panels of role-played specialists or simulated clinics (what is being moved outside?)
   - writing database queries over EHR tables (what is being moved outside?)
   - handing calculations / risk scores / image analysis to validated tools (why not let
     the model generate them?)
   - knowing when to ask the patient more questions; tracking multiple visits (what is
     being moved outside?)

## Passage 5 — §2.2 closing point (~70 words)

1. What do ALL of these systems quietly assume, without any paper saying it?
2. What happens to the system's picture of the patient at every new step?
3. What does none of them carry forward through a whole hospital admission?

## Passage 6 — §2.4, regulation and the human backstop (~85 words)

1. What did researchers show general-purpose models already produce (without being asked)?
2. The proposed governance for such software demands what protections? (three things,
   your words — the quoted term "unconfined non-deterministic clinical software" stays
   verbatim, in quotes)
3. The one meta-analysis of clinicians working WITH LLMs found what two sobering things?

## Passage 7 — §2 final synthesis (~60 words)

1. Across all four literatures, what four requirements keep being named? (grounded
   recommendations / calibrated confidence / inspectable trails / structured oversight —
   your words)
2. What has no published system done with those four requirements? (two verbs matter:
   *implemented together* and *measured*)
3. And what is this paper's answer to that?
   Keep a hedge like "as far as we found / to the best of our knowledge."

## Passage 8 — §3.1, design overview (~140 words)

1. What research approach guided the design? (build a thing to close identified gaps, then
   judge it against explicit measurements — your words)
2. Name the six layers in order, your phrasing (data / memory / reasoning & knowledge /
   agent orchestration / clinical decision / trustworthy AI).
3. What closes the loop at the top? (two human-facing things)
4. The trustworthy-AI panel watches every layer — name its five elements your way
   (explainability, audit logs, safety checks, bias monitoring, human oversight).
5. What does Figure 1 show? What does Table 1 make explicit? Why does the boundary between
   "done in the pilot" vs "planned" matter to an honest reader?

## Passage 9 — §3.2, the memory layer (~110 words)

1. The big idea in one line: what does this framework treat the patient's own record as?
2. The four memory stores — a few words each:
   - short-term working context (what's in it?)
   - long-term patient memory (what four record types?) 🔒 admissions, diagnoses,
     medications, procedures
   - vector database (over what?)
   - clinical context memory (for what episode?)
3. When a lab value gets corrected, what happens to the old value? (replaced but not…?)
4. Why does retrieval respect timestamps — what must the evidence set be limited to?

## Passage 10 — §3.6, metrics 3–5 (~130 words; definition block — short plain sentences win)

1. Metric 3, catch rate: if experts separately decide some recommendations are ungrounded,
   what question does the gate's catch rate answer? And why fix a clinician-review budget?
2. Metric 4, trail faithfulness: a logged evidence reference counts as faithful only if it
   passes which TWO checks? (points to the record it claims + the value matches what the
   system used)
3. Why does a partially-correct reference (right table, wrong row; an outdated value) count
   as unfaithful?
   🔒 keep exactly: ±5 percentage points, 95% confidence, p = 0.5, ≈385 references (or the
   full trail when smaller)

## Passage 11 — §4.5, three design consequences (~110 words)

1. Who should choose the evidence window and the signal threshold — and why is that not an
   engineering decision?
2. When someone reports a gate operating point, what must always be shown next to the
   false-alert suppression — and why?
3. What happens to alerts the gate blocks? (never silently discarded — where do they go,
   who can still act on them, and what does that mean about the gate's role vs the
   clinician's?)

## Passage 12 — §5.2, the pilot gate's rule (~75 words)

1. The gate lets an alert through only when what condition is met?
   🔒 at least *m* distinct signals · within the six hours before the decision
   🔒 the signal list stays verbatim: tachycardia, hypotension, tachypnea, hypoxemia,
   temperature derangement, elevated lactate, leukocytosis or leukopenia, rising creatinine
   or bilirubin, thrombocytopenia
2. What did every gate decision write down, and how was the trail's honesty then measured?

## Passage 13 — §5.3, timeline results (~45 words)

1. Say what these results mean in your words, numbers unchanged:
   🔒 all 140 stays · 2.9 s total · median 438 events per stay · IQR 236–798
2. 🔒 43% of stays had at least one prior admission — why does that matter for a framework
   built on longitudinal history? (what does it prove exists, even in a small cohort?)

## Passage 14 — §5.3, the operating curve (~65 words)

1. As the gate demands more distinct recent signals, what happens to false alerts and what
   happens to true alerts — and which falls faster?
   🔒 m from 1 to 6 · false-alert pass rate 0.90 → 0.05 · true-alert pass rate 0.57 → 0.14
2. What does the chosen operating point deliver?
   🔒 at m = 4: blocks 86% of false alerts, retains 43% of true alerts

---

**When you're done:** send the answers here. Assembly, your approval, placement, then one
rebuild + full verification pass (citations, numbers, tex + docx), a REVISION_REPORT entry,
and the paper is ready for its Turnitin re-run — request the similarity report with it.
