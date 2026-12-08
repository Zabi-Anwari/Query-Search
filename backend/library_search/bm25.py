"""BM25 written from the lecture formula, usable directly or as Qdrant sparse vectors.

    score(q, d) = Σ_{t ∈ q}  IDF(t) · f(t,d)·(k1 + 1) / ( f(t,d) + k1·(1 − b + b·|d|/avgdl) )
    IDF(t)      = ln(1 + (N − df(t) + 0.5) / (df(t) + 0.5))        (always > 0)

The score is a dot product: the document side stores the saturated, length-normalised
term frequency of each term, and the query side stores IDF(t). That is exactly how
the sparse vectors in Qdrant are built, so Qdrant's sparse search returns real BM25.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class SparseWeights:
    """Sorted (index, value) pairs, ready for ``models.SparseVector``."""
    indices: list[int]
    values: list[float]

    def __bool__(self) -> bool:
        return bool(self.indices)


class BM25Index:
    def __init__(self, docs: dict[int, list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        if not docs:
            raise ValueError("BM25Index needs at least one document")
        self.k1 = k1
        self.b = b
        self.doc_ids = list(docs)
        self.tf: dict[int, Counter] = {doc_id: Counter(tokens) for doc_id, tokens in docs.items()}
        self.doc_len: dict[int, int] = {doc_id: len(tokens) for doc_id, tokens in docs.items()}
        self.n_docs = len(docs)
        self.avgdl = sum(self.doc_len.values()) / self.n_docs

        self.df: Counter = Counter()
        for counts in self.tf.values():
            self.df.update(counts.keys())
        self.idf: dict[str, float] = {
            term: math.log(1 + (self.n_docs - df + 0.5) / (df + 0.5)) for term, df in self.df.items()
        }
        # Stable vocabulary indices for sparse vectors
        self.vocab: dict[str, int] = {term: i for i, term in enumerate(sorted(self.df))}

    # ------------------------------------------------------------------ weights
    def term_weight(self, term: str, doc_id: int) -> float:
        """Document side of BM25: saturated TF, normalised by document length."""
        f = self.tf[doc_id].get(term, 0)
        if f == 0:
            return 0.0
        norm = self.k1 * (1 - self.b + self.b * self.doc_len[doc_id] / self.avgdl)
        return f * (self.k1 + 1) / (f + norm)

    def doc_vector(self, doc_id: int) -> SparseWeights:
        pairs = sorted((self.vocab[t], self.term_weight(t, doc_id)) for t in self.tf[doc_id])
        return SparseWeights([i for i, _ in pairs], [w for _, w in pairs])

    def query_vector(self, query_terms: list[str]) -> SparseWeights:
        """Query side of BM25: IDF of each distinct known term (unknown terms add nothing)."""
        pairs = sorted((self.vocab[t], self.idf[t]) for t in set(query_terms) if t in self.vocab)
        return SparseWeights([i for i, _ in pairs], [w for _, w in pairs])

    # ------------------------------------------------------------------ scoring
    def score(self, query_terms: list[str], doc_id: int) -> float:
        return sum(self.idf[t] * self.term_weight(t, doc_id) for t in set(query_terms) if t in self.idf)

    def search(self, query_terms: list[str], allowed: set[int] | None = None) -> list[tuple[int, float]]:
        """All documents with a positive score, best first (ties by id)."""
        results = []
        for doc_id in self.doc_ids:
            if allowed is not None and doc_id not in allowed:
                continue
            s = self.score(query_terms, doc_id)
            if s > 0:
                results.append((doc_id, s))
        return sorted(results, key=lambda x: (-x[1], x[0]))
