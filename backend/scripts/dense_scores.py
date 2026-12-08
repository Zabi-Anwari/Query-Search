"""Cosine scores of every test query against the library, to choose the relevance threshold.

For each query: the score of its expected document(s), the best *other* document,
and (for queries that should have no good match) the best score of all.
A good threshold sits above every negative query's best score and below the
targets of the queries we want semantic search to find.

Usage:  python backend/scripts/dense_scores.py
"""

from __future__ import annotations

import sys

from qdrant_client import QdrantClient

from library_search.config import Settings
from library_search.data import load_queries
from library_search.search import Filters, SearchEngine


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    engine = SearchEngine(Settings(), client=QdrantClient(":memory:")).build()
    negatives, targets = [], []
    print(f"{'id':<4} {'expect':<14} {'target':>7} {'best other':>11}  query")
    for q in load_queries():
        if not q.query.strip():
            continue
        filters = Filters.from_dict(q.filters)
        response = engine.search(q.query, mode="semantic", filters=filters, limit=15, min_score=None)
        scores = {h.document.id: h.score for h in response.hits}
        target = max((scores.get(i, float("nan")) for i in q.expected), default=float("nan"))
        other = max((s for i, s in scores.items() if i not in q.expected), default=float("nan"))
        print(f"{q.id:<4} {q.expect:<14} {target:>7.3f} {other:>11.3f}  {q.query}"
              + (f"  {q.filters}" if q.filters else ""))
        if q.expect == "no_good_match":
            negatives.append((q.id, other))
        elif q.expected:
            targets.append((q.id, target))
    print("\nhighest score among no-match queries:", max(negatives, key=lambda x: x[1]))
    print("lowest target score:                 ", min(targets, key=lambda x: x[1]))


if __name__ == "__main__":
    main()
