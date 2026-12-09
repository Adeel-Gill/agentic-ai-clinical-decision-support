# 3. Methodology

## 3.1 Design Overview

The framework is guided by a design-science approach [hevner2004design]: building a
functional tool to fix specific gaps and then testing it against concrete metrics. Six
sequential layers organize the architecture — data, memory, reasoning and knowledge, agent
orchestration, clinical decision, and trustworthy AI — and the loop is closed at the top by a
clinician dashboard and a structured human-in-the-loop validation process. A cross-cutting
governing panel monitors every layer through five core elements: explainability, detailed
audit logs, active safety checks, bias monitoring, and direct human oversight. Figure 1 maps
out the overall system architecture running on MIMIC-IV, while Table 1 outlines exactly which
parts of the system have been built and tested versus those that are still just designs — an
explicit separation so a reader can clearly tell what is already a working pilot study
(Section 5) versus what is still a planned future evaluation (Section 3.6).

Table: Component status: designed, implemented, and evaluated.
| Component | Designed | Implemented | Evaluated |
| Patient-timeline memory (construction, management, retrieval) | Yes | Yes (non-LLM) | Pilot (Section 5) |
| Timestamp-aware retrieval | Yes | Yes | Pilot: latency, no future data |
| Early-warning baseline | Yes | Yes | Pilot: AUROC with proxy labels |
| Verification gate (rule-based form) | Yes | Yes | Pilot: operating curve |
| Audit trail with measured resolvability | Yes | Yes | Pilot: 183/183 references |
| Seven LLM agents and coordinator | Yes | Scaffold only | Planned (Section 3.6) |
| Guideline and literature RAG | Yes | No | Planned (Section 3.6) |
| Calibrated confidence estimation | Yes | No | Planned (Section 3.6) |
| Human-in-the-loop review protocol | Yes | UI prototype | Planned (Section 3.6) |
| Longitudinal evaluation on full MIMIC-IV | Yes | No | Planned (Section 3.6) |

## 3.2 Patient-Timeline Retrieval

In this framework, the patient's own record is not just input: the longitudinal EHR
trajectory becomes a first-class retrieval corpus alongside external medical knowledge. Four
stores hold it — short-term working context; long-term patient memory covering admissions,
diagnoses, medications, and procedures; a vector database over clinical notes and events; and
clinical context memory for the active monitoring episode. Memory operations follow the
construction, management, and retrieval decomposition of the agent-memory literature
[wu2025memory], and every write is an explicit event tied to its source record. When a lab
value is corrected, the new value supersedes the old one but does not erase the predecessor
from the history. Timestamps ensure that retrieved evidence is strictly limited to what was
actually knowable at the moment the decision was made. Retrieval-augmented generation
then draws on both corpora, the patient timeline and guideline or literature knowledge
[lewis2020rag; singh2025agenticrag], and every recommendation can therefore cite
patient-specific evidence rather than population-level knowledge alone
[zhao2025medrag; ke2025ragfitness].

## 3.3 Agent Orchestration

This subsection describes designed, not demonstrated, behavior: as Table 1 records, the
seven agents exist only as an implementation scaffold (typed interfaces, message schemas,
and placeholder reasoning stubs), and no LLM-based reasoning ran in the pilot of Section 5,
whose intelligence resided entirely in a logistic-regression baseline and a rule-based gate.
In the full system, a coordinator agent will delegate to seven specialized agents
(monitoring, planner, diagnosis, risk prediction, treatment recommendation, explanation, and
verification), each of which will use ReAct-style reasoning internally [yao2023react].
Coordination will follow a hub-and-spoke topology: all inter-agent messages will pass
through the coordinator, a choice motivated by adversarial evidence that multi-agent
topology governs how far a compromised agent's influence spreads, with open
shared-communication designs proving most vulnerable to contamination [chen2025medsentry];
routing every message through one auditable point will also serve the audit-trail
requirement of Section 3.4. Tool access will use the Model Context Protocol (MCP), and
inter-agent exchange will follow Agent-to-Agent (A2A)-style conventions, the two
interoperability protocols named in the index terms [ehtesham2025protocols], keeping the
prototype composable with hospital tooling. External tools will follow the validated-tool
principle of RiskAgent and TxAgent: calculations and lookups will be delegated to auditable
components rather than generated [liu2025riskagent; gao2025txagent].

## 3.4 Verification Gate and Audit Trail

The verification agent is the framework's distinguishing safety component; only its
rule-based form has been implemented and exercised (Section 5), and the LLM-based form
described here is designed, not built. In the full system, every candidate recommendation
will be checked on three axes: (a) evidential grounding, i.e. whether the claim is
entailed by the retrieved patient evidence and guidelines, screened against known classes of
medical hallucination [kim2025hallucinations]; (b) guideline compliance and conflict with
active orders; and (c) a calibrated confidence estimate that will accompany the recommendation to
the clinician [atf2025uncertainty; guo2017calibration]. Recommendations failing any check will be
blocked and returned with the failure reason. Every check will write to an evidence-linked audit
trail. Whether that trail accurately reflects the evidence the system actually used will be treated
as a measured property rather than an assumed one, using entailment-based spot audits
[es2024ragas]. The confidence value attached to each recommendation will be calibrated post hoc on
a held-out calibration split (temperature scaling, with isotonic regression as a fallback for
non-monotone miscalibration) and its quality will be evaluated by expected calibration error and
reliability diagrams [guo2017calibration]; no output of the current pilot is calibrated.
This combination is designed to align with
emerging regulatory expectations for "unconfined non-deterministic clinical software":
guardrails, moderation, retrieval grounding, and inspectability
[tan2026undcs; weissman2025unregulated].

## 3.5 Human-in-the-Loop Protocol

In the full system, clinicians will receive only verified recommendations, each with linked
evidence, a calibrated confidence estimate, and an explanation. Review will be structured
rather than free-form: approve, modify, or reject, with reasons captured into memory. The
choice reflects meta-analytic evidence that unstructured clinician–LLM collaboration
produces gains too uncertain to build on [wang2026collaboration]. Rejections and
modifications will feed the monitoring loop as supervision signals.

## 3.6 Planned Evaluation Design

This subsection specifies the full evaluation of the LLM-based framework; it is designed but
has not yet been executed. The only completed empirical work in this paper is the non-LLM
pilot reported in Section 5, and no result below should be read as obtained. The planned
full evaluation uses MIMIC-IV [johnson2023mimic] cohorts (sepsis and deterioration use cases;
Sepsis-3 labels [singer2016sepsis3; vincent1996sofa]) and scores the system on longitudinal
tracking, not one-shot prediction. Clinical ground truth is defined concretely per use case:
in-hospital mortality from discharge disposition, sepsis onset time under the Sepsis-3
criteria applied to the recorded observations [singer2016sepsis3], and, for treatment
recommendations, concordance with the interventions documented in the record, adjudicated by
clinician review where the record is ambiguous. The primary metrics are defined as follows.
(1) Decision quality: discrimination (AUROC) and calibration of predicted risk against these
labels, compared with revisited MIMIC-IV baselines [lovon2025mimic]. (2) Grounding rate: of
the atomic claims extracted from a recommendation, the fraction entailed by at least one
retrieved patient-evidence item, following RAG-evaluation practice [es2024ragas]. (3) Verification-gate effectiveness: the catch rate answers what fraction of
recommendations independently judged ungrounded the gate successfully blocks, under a fixed
clinician-review budget reflecting realistic, capped review resources. (4) Audit-trail
faithfulness: a logged reference counts as faithful only if it points back to its original
raw source record and matches the exact clinical value the system actually utilized; the
human spot-audit sample is sized to keep the faithfulness estimate within ±5 percentage
points at 95% confidence, assuming the maximum-variance baseline p = 0.5 (approximately 385
references, or the full trail when smaller). Adjudication is strictly binary: any partial
error — resolving to the right table but the wrong row, or citing an outdated value — counts
as completely unfaithful.: among recommendations independently judged ungrounded, the
fraction the gate blocks (catch rate) at a fixed clinician-review budget. (4) Audit-trail
faithfulness: the fraction of logged evidence references that both re-resolve to the source
record and match the value the system actually used, under human spot audit of a random
sample sized to bound the faithfulness estimate within ±5 percentage points at 95%
confidence, assuming the maximum-variance baseline p = 0.5 (approximately 385 references, or
the full trail when smaller). Adjudication is strictly binary: a reference that is partially
correct, for example resolving to the right table but the wrong row or to a superseded
value, counts as unfaithful. (5)
Recommendation quality: rubric-graded scores in the style of physician-rubric benchmarks
[arora2025healthbench; jiang2025medagentbench]. Ablations remove patient-timeline retrieval,
the verification gate, and longitudinal memory in turn, isolating each claimed contribution.
Statistical comparisons follow standard practice for correlated classifiers
[delong1988comparing; dietterich1998approximate] with false-discovery control
[benjamini1995controlling].
