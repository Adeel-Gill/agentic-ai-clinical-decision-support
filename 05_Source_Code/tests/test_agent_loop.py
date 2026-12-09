"""End-to-end agent-loop tests against the deterministic mock (zero cost)."""

from __future__ import annotations

from datetime import datetime, timedelta

from acdss.data.mimic_loader import PatientRecord, VitalSign
from acdss.llm.mock_client import MockLLMClient
from acdss.memory.clinical_context import ClinicalContext
from acdss.orchestration.runner import CaseRunner

T0 = datetime(2020, 1, 1, 8, 0)


def _vitals(hr_last: float) -> list[VitalSign]:
    return [VitalSign(label="heart_rate", value=v, unit="bpm",
                      charttime=T0 + timedelta(hours=i))
            for i, v in enumerate([80, 85, 95, hr_last])]


def _context(hr_last: float = 125.0) -> ClinicalContext:
    return ClinicalContext(
        patient=PatientRecord(patient_id="p1", age=67, sex="F",
                              admission_dx="pneumonia", vitals=_vitals(hr_last)),
        history_summary="prior admission for CHF",
    )


def _canned() -> MockLLMClient:
    return MockLLMClient({
        "candidate diagnoses": {
            "differential": [{"condition": "sepsis", "likelihood": 0.7,
                              "evidence": ["E1"]}],
            "summary": "sepsis likely", "confidence": 0.8, "rationale": "r"},
        "probability of each outcome": {
            "scores": {"mortality": 0.2, "prolonged_los": 0.4, "sepsis": 0.7,
                       "icu_readmit_30d": 0.1},
            "drivers": ["tachycardia [E1]"], "summary": "elevated risk",
            "confidence": 0.75, "rationale": "r"},
        "next clinical actions": {
            "options": [{"intervention": "blood cultures + empiric antibiotics",
                         "guideline_basis": "sepsis bundle"}],
            "summary": "start bundle", "confidence": 0.7, "rationale": "r"},
        "clinician-facing rationale":
            "Tachycardia with suspected infection [E1] supports a sepsis workup.",
    })


RETRIEVER = lambda ctx: ["chartevents:tachycardia 125 bpm at 11:00"]  # noqa: E731


def test_alerted_case_runs_full_path_and_verifies() -> None:
    runner = CaseRunner(_canned(), retriever=RETRIEVER)
    result = runner.run_case(_context(hr_last=125.0))
    assert not result.short_circuited
    assert set(result.outputs) == {"planner", "data_retrieval", "monitoring",
                                   "coordinator", "diagnosis", "risk",
                                   "treatment", "explanation", "verification"}
    assert result.verified, result.outputs["verification"].violations
    assert result.requires_human_review  # HITL invariant can never be False
    assert result.outputs["risk"].scores["sepsis"] == 0.7


def test_stable_case_short_circuits() -> None:
    runner = CaseRunner(_canned(), retriever=RETRIEVER)
    result = runner.run_case(_context(hr_last=88.0))
    assert result.short_circuited
    assert "diagnosis" not in result.outputs
    assert result.total_input_tokens == 0  # no LLM reasoning spent on stable cases


def test_envelopes_are_complete_and_replayable() -> None:
    runner = CaseRunner(_canned(), retriever=RETRIEVER)
    result = runner.run_case(_context())
    assert len(result.envelopes) == 9
    for env in result.envelopes:
        assert env.case_id == result.case_id and env.trace_id and env.finished_utc
    by_agent = {e.agent: e for e in result.envelopes}
    assert by_agent["verification"].depends_on == sorted(
        ["diagnosis", "risk", "treatment", "explanation"])
    assert by_agent["diagnosis"].evidence_refs  # provenance captured
    assert result.total_input_tokens > 0 and result.total_output_tokens > 0


def test_gate_blocks_ungrounded_citation() -> None:
    client = _canned()
    client.register("candidate diagnoses", {
        "differential": [{"condition": "sepsis", "likelihood": 0.7,
                          "evidence": ["E9"]}],  # E9 does not exist
        "summary": "s", "confidence": 0.8, "rationale": "r"})
    result = CaseRunner(client, retriever=RETRIEVER).run_case(_context())
    assert not result.verified
    assert any("E9" in v for v in result.outputs["verification"].violations)


def test_gate_blocks_low_confidence() -> None:
    client = _canned()
    client.register("next clinical actions", {
        "options": [{"intervention": "x", "guideline_basis": "g"}],
        "summary": "s", "confidence": 0.2, "rationale": "r"})
    result = CaseRunner(client, retriever=RETRIEVER).run_case(_context())
    assert not result.verified
    assert any("confidence" in v for v in result.outputs["verification"].violations)


def test_timeline_bridge_builds_record_and_retriever() -> None:
    import pandas as pd
    from acdss.orchestration.measure_tokens import (make_retriever,
                                                    record_from_timeline)
    from acdss.pilot.timeline import Timeline

    t = pd.Timestamp("2020-01-01 08:00")
    events = pd.DataFrame([
        (t, "vital", "heart_rate", 120.0, "bpm", None, "icu/chartevents", 0),
        (t, "lab", "lactate", 4.2, "mmol/L", True, "hosp/labevents", 1),
        (t, "med", "vancomycin", None, None, None, "hosp/prescriptions", 2),
        (t - pd.Timedelta(days=30), "prior_admission", "EMERGENCY", None, None,
         None, "hosp/admissions", 3),
    ], columns=["t", "etype", "label", "value", "unit", "abnormal", "source", "source_row"])
    tl = Timeline(subject_id=1, hadm_id=2, stay_id=3, intime=t, outtime=t,
                  hospital_expire_flag=0, anchor_age=70, gender="M", events=events)

    record, history = record_from_timeline(tl, t + pd.Timedelta(hours=1))
    assert [v.label for v in record.vitals] == ["heart_rate"]
    assert [v.label for v in record.labs] == ["lactate"]
    assert record.medications == ["vancomycin"]
    assert history.startswith("1 prior admission(s)")

    hits = make_retriever(tl, t + pd.Timedelta(hours=1))(None)
    assert any(h.startswith("hosp/labevents:lactate=4.2") for h in hits)
