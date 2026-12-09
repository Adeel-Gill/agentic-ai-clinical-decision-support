# 2. Related Work

Looking at each system separately would hide their shared gaps and hidden limitations.
Instead, this review asks four questions of every system: how the agents are built, their
actual roles in medicine, where they get their information, and how to trust their results.
Together, the answers show the main problem this study solves.

## 2.1 How Agents Are Built

Research on agentic systems first established the core competencies and architectural
foundations of single agents. In this first wave, ReAct integrated reasoning and acting,
allowing the agent to alternate between thinking about the problem and taking action
[yao2023react]; Toolformer learned how to use external tools automatically, without manual,
hand-labeled training data [schick2023toolformer]; and the period's surveys argued that a
complete agent needs a memory layer to store context, a planning system to plot out steps,
and self-reflection to review its actions [wang2024survey; shinn2023reflexion]. A second wave
focused on how multiple agents can collaborate and coordinate with one another, and its
systems answered the coordination question in three ways: AutoGen through natural
conversation between the agents themselves [wu2024autogen], CAMEL through assigned social
roles and identities [li2023camel], and MetaGPT through standard operating procedures and
workflows [hong2024metagpt]. The
third wave is consolidation. Collaboration patterns now have a formal taxonomy
[tran2025collaboration], cognitive modules a brain-inspired reference blueprint
[liu2025foundationagents], memory a construction–management–retrieval decomposition
[wu2025memory], and inter-agent communication a set of emerging wire protocols
[ehtesham2025protocols]. The distinction between a tool-using agent and an orchestrated
agentic ecosystem has itself been formalized, with healthcare cited among the application
domains where the orchestrated form matters most [sapkota2025agents].

For present purposes the significance of this maturation is double-edged. It means a clinical
framework can be assembled from settled components, so integration alone earns no novelty.
It also means the open problems are no longer architectural: nothing in this infrastructure
literature says what a *clinical* agent should be grounded in, or how its outputs should be
verified before they reach a patient. Those questions belong to the application layer, and
the infrastructure work is silent on them by design.

## 2.2 What Medical Agents Do

Work applying language models to medicine splits into two generations distinguished by where
capability resides. In the first generation, capability lived directly inside the model's own parameters: these
models could store and recall medical facts [singhal2023clinical], answer expert-level
licensing exam questions [singhal2025medpalm2], process multimodal inputs instead of just
text [tu2024generalist], and run locally as open-weights models [toma2023clinicalcamel]. In
the second generation, capabilities moved outward into designed structures and frameworks
built around the model itself — and which structure a system builds is what sets it apart.
Specialist panels and simulated clinics move *deliberation* — the collaborative clinical
reasoning process — outside the model
[tang2024medagents; li2024agenthospital; schmidgall2024agentclinic]. EHR-query systems move
*record access*, the mechanism for querying and reading patient databases, outside
[shi2024ehragent]. Tool-calling frameworks hand precise math, clinical scoring, and image
analysis to validated external tools, to avoid relying on or trusting the model's raw text
generation [gao2025txagent; liu2025riskagent; fallahpour2025medrax]. And some systems move
the *interaction policy* — managing how the system converses and coordinates dialogue over
time — outside, knowing when to keep asking questions instead of answering
[feng2025doctoragent] and tracking information across visits
[palepu2025disease; saab2025multimodal].

These designs, different as they are, silently assume that the patient only exists for the
brief duration of an individual prompt. No matter which structure sits outside the model, the
patient's state has to be completely reconstructed from scratch at each new step of the
interaction — and none of these systems maintains or carries forward a persistent,
evidence-linked model of a real patient throughout an entire hospital admission. The broadest survey of the area finds the research effort concentrated on clinical
decision-making while naming implementation barriers among the field's central open
challenges [wang2025baymax]. The gap this paper targets sits at the intersection of those
two observations.

## 2.3 What Retrieval Is Grounded In

Retrieval-augmented generation earned its place as the default hallucination mitigation
[lewis2020rag; gao2023rag], and its refinements track a single trajectory: giving the model
more control over its own evidence, first through self-critique of retrieved passages
[asai2024selfrag], then by folding planning, iteration, and reflection over retrieval into
the agent loop itself [singh2025agenticrag]. Medical instantiations follow the same
trajectory while narrowing the corpus to curated clinical knowledge, whether a diagnostic
knowledge graph [zhao2025medrag] or perioperative guidelines, where grounding measurably
outperformed clinicians in a bounded assessment task [ke2025ragfitness]. Across this RAG
line, the direction of grounding has not varied: external knowledge is the corpus and the
patient is the query.

A newer line of work has begun to treat the longitudinal record itself as the substrate, and
it deserves separate attention. CliCARE compiles a patient's cancer EHR into a temporal
knowledge graph and aligns it with guideline knowledge to generate recommendations,
evaluated on MIMIC-IV among other data [li2026clicare]. Traj-CoA and its successor TrajOnco
process multi-year records with chains of summarizing agents whose distilled timelines feed
cancer risk prediction [zeng2025trajcoa; zeng2026trajonco]. TIMER benchmarks and
instruction-tunes temporal reasoning grounded to segments of real longitudinal records
[cui2025timer], and RGAR iteratively refines retrieval between the EHR context attached to a
question and external knowledge [liang2025rgar]. These systems establish that longitudinal
grounding is both feasible and valuable. They also sharpen, rather than close, the opening
this work occupies: in each, the patient record serves prediction, summarization, or
question answering as input to be compressed or aligned, not as timestamp-addressable
evidence coupled to individual recommendations; none verifies a recommendation against the
evidence retrieved for it; none measures the faithfulness of an audit trail; and their
evaluations score endpoint accuracy rather than sustained tracking of one admission. What
remains unoccupied, within the literature reviewed for this study, is the integration this
paper proposes and instruments: timestamp-aware retrieval from the patient timeline, coupled
to recommendation-level verification and a measured audit trail, evaluated longitudinally on
de-identified real-world ICU records.

## 2.4 How Trust Would Be Established

Whether these systems can be trusted is being addressed by three literatures that do not yet
meet. Evaluation research is moving benchmarks toward realism, placing agents inside a
FHIR-compliant virtual EHR with physician-authored tasks [jiang2025medagentbench], grading
open-ended conversations against physician-written rubrics [arora2025healthbench], and
cataloguing which agent capabilities current benchmarks measure, with safety flagged as the
persistent omission [yehudai2025evaluation]. On de-identified real-world records, the evidence is thinner and
more sobering: revisited MIMIC-IV baselines find fine-tuned language models merely
competitive with tabular classifiers on one-shot prediction, with zero-shot models trailing
both [lovon2025mimic], and the single prospective deployment, an LLM adjudicating
high-uncertainty sepsis alerts in silent mode, earns that role by augmenting a conventional
predictor rather than replacing it [shashikumar2025sepsis].

Safety research, meanwhile, characterizes the failure modes that evaluation should be
catching: taxonomies of medical hallucination grounded in clinician annotation
[kim2025hallucinations], the case that clinical systems must communicate calibrated
uncertainty rather than bare answers [atf2025uncertainty], threat models spanning an agent's
reasoning, memory, and tools [yu2025trustagent], and adversarial evidence that multi-agent
topology determines how far a compromised agent's influence spreads [chen2025medsentry].
Regulators form the third literature. General-purpose models are already generating outputs
that meet the regulatory criteria of a medical device [weissman2025unregulated], and proposed
governance for "unconfined non-deterministic clinical software" demands three protective
shields: structural guardrails, system moderation, and thorough inspectability [tan2026undcs].
The human backstop is not a settled answer either: the meta-analysis of clinician–LLM
collaboration revealed that performance improvements are statistically fragile, and these
combined efforts still produce a non-trivial rate of errors [wang2026collaboration].

Each of these research areas keeps naming the same four requirements: evidence-grounded
recommendations, calibrated confidence scores, inspectable audit trails, and structured
clinician oversight. No published system, as far as we found, has implemented all four of
these safeguards together and measured their performance end-to-end on de-identified
real-world clinical records. This paper proposes a clinical framework designed specifically
to combine and test these elements together.
