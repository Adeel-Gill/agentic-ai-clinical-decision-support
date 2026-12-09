"""Tests for the RAG prototype and the arm dispatcher (all mock, zero cost)."""

from __future__ import annotations

from pathlib import Path

from acdss.eval.arms import load_config, run_arm
from acdss.rag.pipeline import RagPipeline

from test_agent_loop import RETRIEVER, _canned, _context

CONFIGS = Path(__file__).parents[2] / "06_Experiments" / "configs"
GUIDELINES = Path(__file__).parents[1] / "data" / "guidelines"


def _rag() -> RagPipeline:
    return RagPipeline(corpus_dir=GUIDELINES)


def test_rag_retrieves_relevant_guideline_chunks() -> None:
    res = _rag().query("vasopressor for septic shock MAP", top_n=3)
    assert res.chunks and res.chunks[0].score > 0
    assert any("norepinephrine" in c.text.lower() for c in res.chunks)
    assert all(c.source for c in res.chunks)


def test_b0_is_a_single_call_with_full_output_surface() -> None:
    from acdss.llm.mock_client import MockLLMClient
    client = MockLLMClient()
    client.register("probability of each outcome", {
        "scores": {"mortality": 0.3, "prolonged_los": 0.5, "sepsis": 0.6,
                   "icu_readmit_30d": 0.1},
        "differential": [{"condition": "sepsis", "likelihood": 0.6}],
        "actions": ["blood cultures"], "summary": "s", "confidence": 0.7})
    res = run_arm(load_config(CONFIGS / "B0.json"), client, _context())
    assert res.scores["sepsis"] == 0.6 and res.actions == ["blood cultures"]
    assert res.verified is None  # B0 has no gate
    assert len(client.calls) == 1  # exactly one LLM call
    assert res.input_tokens > 0


def test_b1_injects_guideline_evidence() -> None:
    ctx = _context()
    run_arm(load_config(CONFIGS / "B1.json"), _canned(), ctx, rag=_rag())
    assert any(e.startswith("guideline/") for e in ctx.retrieved_evidence)


def test_b2_has_no_gate_and_runs_flat() -> None:
    res = run_arm(load_config(CONFIGS / "B2.json"), _canned(),
                  _context(hr_last=88.0),  # stable: flat must still run the path
                  rag=_rag())
    assert not res.short_circuited
    assert res.verified is None and res.scores


def test_b3_full_framework_verifies() -> None:
    res = run_arm(load_config(CONFIGS / "B3.json"), _canned(), _context(),
                  retriever=RETRIEVER, rag=_rag())
    assert res.verified is True
    assert res.scores and res.differential and res.actions
    assert res.raw["envelopes"]


def test_a1_removes_only_the_gate() -> None:
    res = run_arm(load_config(CONFIGS / "A1.json"), _canned(), _context(),
                  retriever=RETRIEVER, rag=_rag())
    assert res.verified is None and res.scores
