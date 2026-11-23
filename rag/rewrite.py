"""Query rewriting: bridge the investor's words and the law's before retrieving.

Our worst failures are vocabulary gaps: "piso usado" in the question, "segundas y ulteriores
entregas de edificaciones" in the law. Two techniques from class, both with the generator of
``/rag`` (Qwen3-1.7B):

* **HyDE**: write a hypothetical passage, in the style of the law, that would answer the
  question, and retrieve with it. It may be wrong; what matters is that it uses the words of
  the documents.
* **Multi-query**: rewrite the question three ways with technical vocabulary, retrieve with
  each (and the original), and fuse the rankings with reciprocal rank fusion (RRF).
"""

from __future__ import annotations

import re

from rag.retriever import Hit

HYDE_PROMPT = (
    "Escribe un párrafo breve, con el estilo y el vocabulario de una ley española o del manual "
    "de la Agencia Tributaria, que responda a esta pregunta. Si no sabes la respuesta exacta, "
    "escríbelo igualmente como si fuera el texto legal. Solo el párrafo.\n\nPregunta: {question}"
)
MULTI_QUERY_PROMPT = (
    "Reescribe esta pregunta de tres formas distintas, usando el vocabulario técnico de la "
    "normativa española (arrendamientos urbanos, IRPF, IVA, ITP, Catastro, hipotecas). Escribe "
    "solo las tres preguntas, una por línea, sin numerar.\n\nPregunta: {question}"
)
REWRITE_SYSTEM_PROMPT = "Eres un experto en derecho inmobiliario y fiscal español."


def parse_queries(text: str, n: int = 3) -> list[str]:
    """The rewritten questions, one per line, without numbering or bullets."""
    lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip() for line in text.splitlines()]
    return [line for line in lines if len(line) > 10][:n]


def rrf(rankings: list[list[Hit]], top_k: int, k: int = 60) -> list[Hit]:
    """Reciprocal rank fusion: sum of 1 / (k + rank) of each chunk over the rankings."""
    scores: dict[str, float] = {}
    chunks = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, 1):
            scores[hit.chunk.id] = scores.get(hit.chunk.id, 0.0) + 1.0 / (k + rank)
            chunks[hit.chunk.id] = hit.chunk
    order = sorted(scores, key=scores.get, reverse=True)[:top_k]
    return [Hit(chunks[cid], scores[cid]) for cid in order]


def hyde_search(question: str, passage: str, bm25, dense, weight_bm25: float, top_k: int):
    """Hybrid search where the dense side embeds the hypothetical passage (as a passage, no
    instruction) and BM25 reads question + passage."""
    import numpy as np

    from rag.retriever import fuse

    vector = np.asarray(dense.embedder.embed_passages([passage]))[0]
    scores = dense.matrix @ vector
    order = np.argsort(-scores)[:20]
    dense_hits = [Hit(dense.chunks[i], float(scores[i])) for i in order]
    bm25_hits = bm25.search(f"{question} {passage}", 20)
    return fuse(bm25_hits, dense_hits, weight_bm25, top_k)
