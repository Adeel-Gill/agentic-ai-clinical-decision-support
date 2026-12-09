# Incident record — credentialed MIMIC-IV data sent to the OpenAI API (2026-12-09)

**Status:** contained. Run stopped; code now refuses non-approved providers. Two decisions
open for the author (disclosure, deletion) — see §5.

## 1. What happened

The Chapter 4 cohort evaluation (H5) was launched at 14:53 EST with the OpenAI API
(`gpt-5-mini`) as the LLM backend. PhysioNet's published policy states that the Credentialed
Data Use Agreement "explicitly prohibits sharing access to the data with third parties,
including sending it through APIs provided by companies like OpenAI"
(<https://physionet.org/news/post/gpt-responsible-use/>, 18 April 2023).

The provider choice traces to assistant advice given during compute planning, which described
the OpenAI API as "DUA-compatible" and deferred the terms check to run time. That check was
never performed. The author relied on the advice in good faith.

## 2. Scope

| Item | Value |
|---|---|
| Window | 14:53 – 15:00 EST, 2026-12-09 |
| ICU stays affected | 10 (of the 100-stay test split) |
| Arm-cases completed | 47 (plus at most ~6 in flight when stopped) |
| Data elements per prompt | age, sex, timestamped vitals and labs (MIMIC shifted dates), medication names, prior-admission types, guideline text; MIMIC `stay_id` used as the patient label |
| Not sent | names, notes text, subject/hadm identifiers, cohort manifest |
| API spend | $0.29 |
| Provider terms | API data not used for training by default; retained up to 30 days for abuse monitoring |

The two earlier paid smoke tests used the open MIMIC-IV demo (no DUA); they are unaffected.

## 3. Containment (done 15:00 EST)

- Run stopped; no evaluation process remains.
- The 47 outputs moved to `C:\data\mimic-iv\cohort\runs\QUARANTINE_openai_2026-12-09\`
  (outside the repo) with a do-not-use note. They will not be used in any analysis.

## 4. Prevention (done)

- `acdss.eval.run_eval.check_provider` refuses any provider not approved for credentialed
  data before reading or writing anything. Allowed: mock, local inference (ollama/local),
  anthropic. OpenAI, Groq and GitHub Models are refused. Tested.
- Prompts no longer carry the MIMIC `stay_id`; the patient label is a neutral placeholder.
  Tested.
- The arm configs no longer pin a provider; the backend is recorded as pending an approved
  route.

## 5. Open decisions (author)

1. **Disclosure to PhysioNet.** Recommended. The breach is small, stopped within minutes and
   self-detected; reporting it is the honest course and protects the credentialed access the
   thesis depends on. A draft is below.
2. **Quarantined outputs.** Recommend deleting once item 1 is settled (or as PhysioNet advises).
3. **Compliant backend for the re-run.** Options from PhysioNet's approved list:
   - Anthropic Claude API — client implemented and unit-tested 2026-12-09
     (`acdss/llm/anthropic_client.py`); needs `pip install anthropic` and an API key, and has
     not yet made a live call. Rough cost for the full ladder, *estimated* from list prices
     assuming token volumes like the gpt-5-mini smoke test (~5k in / ~5k out per multi-agent
     case): Claude Haiku 5.5 ≈ $1; Claude Sonnet 5.5 ≈ $17; Claude Opus 5.5 ≈ $35. Only
     Haiku fits the remaining budget; a one-case smoke on the open demo should confirm the
     real token volume first.
   - Azure OpenAI — needs an Azure subscription plus the human-review opt-out form (approval can take days).
   - Local inference (Ollama) — free, no data leaves the machine; slower, smaller model.
   The choice changes the pinned model, so it should be agreed with the supervisor.

## Draft disclosure to PhysioNet (not sent — author to review and send)

> Subject: Self-report — credentialed MIMIC-IV data sent to OpenAI API
>
> Dear PhysioNet team,
>
> I am a credentialed user (MS AI thesis, The Superior University, Lahore). On 9 December 2026
> I ran an evaluation script that sent structured MIMIC-IV v3.1 data for 10 ICU stays (age,
> sex, timestamped vitals, labs and medication names; no notes text) to the OpenAI API for
> about seven minutes, before I recognised that your policy on online LLM services prohibits
> this. I stopped the run immediately, quarantined the outputs, and added a code-level check
> that refuses non-approved providers. Any re-run will use one of the routes your policy lists.
>
> Please let me know whether any further action is required, including deletion of the
> outputs.
>
> Regards,
> Adeel Masih
