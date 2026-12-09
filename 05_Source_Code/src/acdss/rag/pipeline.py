"""RAG pipeline (Layer 3 — Reasoning / RAG).

Composes retrieval into a single call the agents use to obtain grounded, cited
evidence. The prototype scores guideline chunks by lexical token overlap —
deterministic, dependency-free, auditable. The dense retriever + cross-encoder
reranker stubs (``retriever.py``/``reranker.py``) are the documented scale-out
path and are not exercised by the evaluation.
"""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, Field

from acdss.config import settings

_STOP = {"the", "a", "an", "of", "and", "or", "in", "for", "to", "is", "with",
         "on", "by", "at", "be", "as", "are", "this", "that", "it", "not"}


def _tokens(text: str) -> set[str]:
    raw = (t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP)
    return {t[:-1] if len(t) > 3 and t.endswith("s") else t for t in raw}


class RetrievedChunk(BaseModel):
    """An evidence chunk with provenance for citation."""

    text: str
    source: str
    score: float


class RagResult(BaseModel):
    """Output of a RAG query: composed context plus its supporting chunks."""

    query: str
    context: str
    chunks: list[RetrievedChunk] = Field(default_factory=list)


class RagPipeline:
    """Retrieve guideline chunks by lexical overlap and compose cited context."""

    def __init__(self, corpus_dir: str | Path | None = None) -> None:
        self.corpus_dir = Path(corpus_dir or settings.guidelines_path)
        self._chunks: list[tuple[str, str, set[str]]] | None = None  # (text, source, tokens)
        self._df: dict[str, int] = {}

    def _load(self) -> list[tuple[str, str, set[str]]]:
        if self._chunks is None:
            self._chunks = []
            for path in sorted(self.corpus_dir.glob("*.md")):
                body = path.read_text(encoding="utf-8")
                for para in re.split(r"\n\s*\n|\n(?=- )", body):
                    para = para.strip()
                    if para and not para.startswith(("#", "Source:")):
                        toks = _tokens(para)
                        self._chunks.append((para, path.stem, toks))
                        for t in toks:
                            self._df[t] = self._df.get(t, 0) + 1
        return self._chunks

    def query(self, query: str, top_k: int = 10, top_n: int = 5) -> RagResult:
        """Return grounded context for ``query``: rare matched terms weigh more (IDF)."""
        q = _tokens(query)
        chunks = self._load()
        scored = sorted(
            ((sum(1.0 / self._df[t] for t in q & toks), text, source)
             for text, source, toks in chunks),
            key=lambda x: x[0], reverse=True)
        chunks = [RetrievedChunk(text=t, source=s, score=round(sc, 3))
                  for sc, t, s in scored[:top_n] if sc > 0]
        context = "\n\n".join(f"[{c.source}] {c.text}" for c in chunks)
        return RagResult(query=query, context=context, chunks=chunks)
