"""Data-retrieval agent — pulls records and evidence via tools.

Bridges the agents to the data/RAG layers through the MCP tools
(``query_ehr``, ``search_guidelines``). Populates the ClinicalContext.
"""

from __future__ import annotations

from pydantic import Field

from acdss.agents.base import Agent, AgentInput, AgentOutput


class DataRetrievalOutput(AgentOutput):
    """Records/evidence fetched for the assessment."""

    agent: str = "data_retrieval"
    retrieved_sources: list[str] = Field(default_factory=list)


class DataRetrievalAgent(Agent[AgentInput, DataRetrievalOutput]):
    """Owns every read from the data layer: populates the context's evidence.

    ``retriever`` is injected (e.g. the pilot's timestamp-aware retrieval bound
    to a stay and query time) and must return provenance-tagged strings; the
    agent never fabricates evidence. No LLM call.
    """

    name = "data_retrieval"

    def __init__(self, llm, retriever=None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(llm)
        self.retriever = retriever

    def run(self, inp: AgentInput) -> DataRetrievalOutput:
        items = list(self.retriever(inp.context)) if self.retriever else []
        for item in items:
            if item not in inp.context.retrieved_evidence:
                inp.context.retrieved_evidence.append(item)
        sources = sorted({i.split(":", 1)[0] for i in items if ":" in i})
        return DataRetrievalOutput(
            retrieved_sources=sources or (["context"] if inp.context.retrieved_evidence else []),
            summary=f"{len(items)} evidence item(s) retrieved",
            confidence=1.0, rationale="timestamp-aware retrieval; no generation")
