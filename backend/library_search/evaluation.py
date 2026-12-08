"""Evaluation of BM25, semantic and hybrid search on the query test matrix.

For every query with an expected document we record, per method:
  * the top-3 document ids,
  * hit@3            – is an expected document in the top 3?
  * reciprocal rank  – 1 / (rank of the first expected document), 0 if not found
                       (its mean over queries is the MRR).
The *observed winner* is the set of methods with the best reciprocal rank, which
we compare with the winner predicted before the engine existed.

Queries that should find nothing check the "no good match" behaviour instead;
the empty query checks validation; G1 checks paging; I3 checks case-insensitivity.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .data import TestQuery
from .search import MODES, QueryError, SearchEngine, SearchResponse

METHODS = ("bm25", "semantic", "hybrid")
DEPTH = 15  # rank the whole library, so reciprocal ranks below 3 are visible too


@dataclass
class MethodResult:
    mode: str
    top: list[int]
    scores: list[float]
    rank: int | None                 # rank of the first expected document (from 1)
    no_good_match: bool
    suggestion: str | None

    @property
    def hit_at_3(self) -> bool:
        return self.rank is not None and self.rank <= 3

    @property
    def reciprocal_rank(self) -> float:
        return 1.0 / self.rank if self.rank else 0.0


@dataclass
class QueryResult:
    query: TestQuery
    methods: dict[str, MethodResult] = field(default_factory=dict)
    passed: bool | None = None       # behaviour check (no match / paging / validation / same_as / all_in_top)
    note: str = ""

    @property
    def winners(self) -> set[str]:
        ranked = {m: r.reciprocal_rank for m, r in self.methods.items()}
        if not ranked or max(ranked.values()) == 0:
            return set()
        best = max(ranked.values())
        return {m for m, rr in ranked.items() if rr == best}

    @property
    def prediction_ok(self) -> bool | None:
        predicted = self.query.predicted_winner
        if predicted == "n/a" or not self.methods:
            return None
        if predicted == "all":
            return all(r.hit_at_3 for r in self.methods.values())
        return predicted in self.winners and self.methods[predicted].hit_at_3


def _first_expected_rank(response: SearchResponse, expected: tuple[int, ...]) -> int | None:
    for hit in response.hits:
        if hit.document.id in expected:
            return hit.rank
    return None


def _all_ranks(response: SearchResponse, expected: tuple[int, ...]) -> list[int | None]:
    ranks = {h.document.id: h.rank for h in response.hits}
    return [ranks.get(i) for i in expected]


def evaluate_query(engine: SearchEngine, q: TestQuery) -> QueryResult:
    result = QueryResult(q)

    if q.expect == "validation_error":
        try:
            engine.search(q.query)
        except QueryError as error:
            result.passed, result.note = True, f"rejected: {error}"
        else:
            result.passed, result.note = False, "was not rejected"
        return result

    if q.expect == "pagination":
        ok, notes = True, []
        for mode in ("semantic", "hybrid"):
            seen, totals = [], set()
            for page in range(q.pages):
                r = engine.search(q.query, mode=mode, offset=page * q.page_size, limit=q.page_size)
                totals.add(r.total)
                seen.extend(h.document.id for h in r.hits)
            good = len(seen) == len(set(seen)) and len(totals) == 1 and len(seen) == min(totals.pop(), q.page_size * q.pages)
            ok &= good
            notes.append(f"{mode}: {len(seen)} result{'' if len(seen) == 1 else 's'} in {q.pages} requested pages, "
                         f"{'no duplicates/gaps' if good else 'PROBLEM'}")
        result.passed, result.note = ok, "; ".join(notes)
        return result

    for mode in METHODS:
        r = engine.search(q.query, mode=mode, filters=q.filters, limit=DEPTH)
        result.methods[mode] = MethodResult(
            mode=mode,
            top=[h.document.id for h in r.hits[:3]],
            scores=[h.score for h in r.hits[:3]],
            rank=_first_expected_rank(r, q.expected),
            no_good_match=r.no_good_match,
            suggestion=r.correction.suggestion,
        )
        if q.expect == "all_in_top":
            ranks = _all_ranks(r, q.expected)
            result.methods[mode].rank = max(ranks) if all(ranks) else None

    if q.expect == "no_good_match":
        flags = {m: r.no_good_match for m, r in result.methods.items()}
        result.passed = all(flags.values())
        result.note = ", ".join(f"{m}: {'no match' if f else 'returned ' + str(result.methods[m].top)}"
                                for m, f in flags.items())
    elif q.expect == "same_as":
        same = all(
            [h.document.id for h in engine.search(q.query, mode=m, limit=DEPTH).hits]
            == [h.document.id for h in engine.search(q.same_as_query, mode=m, limit=DEPTH).hits]
            for m in METHODS
        )
        result.passed, result.note = same, f"“{q.query}” vs “{q.same_as_query}”: {'identical' if same else 'DIFFERENT'}"
    elif q.expect == "all_in_top":
        result.passed = all(r.hit_at_3 for r in result.methods.values())
    return result


def evaluate(engine: SearchEngine, queries: list[TestQuery]) -> list[QueryResult]:
    return [evaluate_query(engine, q) for q in queries]


def summarize(results: list[QueryResult], only_report: bool = False) -> dict[str, dict[str, float]]:
    """hit@3 rate and MRR per method over the queries that have expected documents."""
    ranked = [r for r in results if r.methods and r.query.expected and (r.query.in_report or not only_report)]
    summary = {}
    for mode in METHODS:
        rows = [r.methods[mode] for r in ranked]
        summary[mode] = {
            "queries": len(rows),
            "hit@3": sum(m.hit_at_3 for m in rows) / len(rows) if rows else 0.0,
            "MRR": sum(m.reciprocal_rank for m in rows) / len(rows) if rows else 0.0,
        }
    return summary


__all__ = ["METHODS", "MODES", "MethodResult", "QueryResult", "evaluate", "evaluate_query", "summarize"]
