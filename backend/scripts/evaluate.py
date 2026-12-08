"""Print the evaluation of BM25 / semantic / hybrid on the query test matrix.

Usage:  python backend/scripts/evaluate.py [--all]
  default: the queries marked for the IWS report, plus every behaviour check
  --all:   every query
"""

from __future__ import annotations

import sys

from qdrant_client import QdrantClient

from library_search.config import Settings
from library_search.data import load_queries
from library_search.evaluation import METHODS, evaluate, summarize
from library_search.search import SearchEngine


def fmt_top(ids: list[int], expected: tuple[int, ...]) -> str:
    return " ".join(f"{i}*" if i in expected else str(i) for i in ids) or "—"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    show_all = "--all" in sys.argv
    engine = SearchEngine(Settings(), client=QdrantClient(":memory:")).build()
    results = evaluate(engine, load_queries())

    print("Top-3 per method (* = expected document)\n")
    print(f"{'id':<4} {'predicted':<9} {'bm25':<12} {'semantic':<12} {'hybrid':<12} {'winner(s)':<22} ok   query")
    for r in results:
        q = r.query
        if not r.methods or not q.expected or not (q.in_report or show_all):
            continue
        cells = [fmt_top(r.methods[m].top, q.expected) for m in METHODS]
        winners = ",".join(sorted(r.winners)) or "none"
        ok = {True: "yes", False: "NO", None: "-"}[r.prediction_ok]
        print(f"{q.id:<4} {q.predicted_winner:<9} {cells[0]:<12} {cells[1]:<12} {cells[2]:<12} {winners:<22} {ok:<4} {q.query}")

    for label, only in (("report queries", True), ("all ranked queries", False)):
        print(f"\nSummary over {label}:")
        for mode, s in summarize(results, only_report=only).items():
            print(f"  {mode:<9} hit@3 = {s['hit@3']:.2f}   MRR = {s['MRR']:.3f}   ({s['queries']} queries)")

    print("\nBehaviour checks:")
    for r in results:
        if r.passed is not None:
            print(f"  {r.query.id:<4} {'PASS' if r.passed else 'FAIL'}  {r.query.query!r:<28} {r.note}")


if __name__ == "__main__":
    main()
