"""Data check for the hybrid search library (written in Phase 1, before the engine).

It checks that:
  * every document has a valid schema, a known category, a sensible year and
    a length of 80-180 words (short enough for all-MiniLM-L6-v2, so no chunking);
  * every query refers to real documents;
  * every feature we planted for a test is really in the data:
      - exact-term queries: the terms are in the expected document,
      - paraphrase queries: NO content word is shared with the expected document,
      - typo queries: the typo is out of vocabulary, the intended word is in it,
        the edit distance is what we claim, and the engine's corrector fixes it,
      - ambiguous words, filters, negatives and highlights behave as planned,
      - queries that should find nothing still find nothing AFTER correction.

It uses the engine's own tokenizer and query corrector, so the checks can never
drift away from what the engine really does (an earlier copy of the correction
rules did drift, and missed "chocolate cake recipe" -> "chocolate make precise").

Usage:  python backend/scripts/validate_data.py
Exit code 1 if a hard check fails.
"""

from __future__ import annotations

import json
import sys
from collections import Counter

from library_search.config import DEFAULT_DATA_DIR, Settings
from library_search.data import CATEGORIES
from library_search.dictionary import model_dictionary
from library_search.fuzzy import QueryCorrector, levenshtein, max_distance
from library_search.tokenizer import content_tokens, tokenize

MIN_WORDS, MAX_WORDS = 80, 180
YEAR_RANGE = (1990, 2026)


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)
        print(f"   ✗ ERROR: {msg}")

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)
        print(f"   ! warning: {msg}")

    @staticmethod
    def ok(msg: str) -> None:
        print(f"   ✓ {msg}")

    @staticmethod
    def info(msg: str) -> None:
        print(f"   · {msg}")


def passes_filters(doc: dict, filters: dict) -> bool:
    if filters.get("category") and doc["category"] != filters["category"]:
        return False
    if filters.get("year_from") and doc["year"] < filters["year_from"]:
        return False
    if filters.get("year_to") and doc["year"] > filters["year_to"]:
        return False
    return True


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    report = Report()
    settings = Settings()

    documents = json.loads((DEFAULT_DATA_DIR / "documents.json").read_text(encoding="utf-8"))
    queries = json.loads((DEFAULT_DATA_DIR / "queries.json").read_text(encoding="utf-8"))["queries"]

    # ------------------------------------------------------------------ documents
    print("\n== Documents ==")
    by_id: dict[int, dict] = {}
    for doc in documents:
        for key, kind in [("id", int), ("title", str), ("category", str), ("year", int), ("text", str)]:
            if not isinstance(doc.get(key), kind):
                report.error(f"document {doc.get('id')}: field '{key}' missing or not {kind.__name__}")
        if doc["id"] in by_id:
            report.error(f"duplicate document id {doc['id']}")
        by_id[doc["id"]] = doc
        if doc["category"] not in CATEGORIES:
            report.error(f"document {doc['id']}: unknown category '{doc['category']}'")
        if not YEAR_RANGE[0] <= doc["year"] <= YEAR_RANGE[1]:
            report.error(f"document {doc['id']}: year {doc['year']} outside {YEAR_RANGE}")

    print(f"   {'id':>3}  {'category':<11} {'year':<5} {'words':>5}  title")
    for doc in documents:
        words = len(doc["text"].split())
        flag = "" if MIN_WORDS <= words <= MAX_WORDS else "   <-- outside 80-180"
        print(f"   {doc['id']:>3}  {doc['category']:<11} {doc['year']:<5} {words:>5}  {doc['title']}{flag}")
        if flag:
            report.error(f"document {doc['id']} has {words} words (allowed {MIN_WORDS}-{MAX_WORDS})")
    print("   per category:", dict(sorted(Counter(d["category"] for d in documents).items())))

    # Tokens per document (title + text, as the engine indexes them)
    doc_tokens = {d["id"]: set(tokenize(d["title"] + " " + d["text"])) for d in documents}
    df = Counter(t for toks in doc_tokens.values() for t in toks)
    vocab = set(df)
    corrector = QueryCorrector(df, settings.min_prefix_length, settings.max_prefix_expansions,
                               settings.typo_prefix_length, model_dictionary(settings.model_name))
    print(f"   vocabulary: {len(vocab)} distinct tokens")

    def docs_with(token: str) -> list[int]:
        return [i for i in by_id if token in doc_tokens[i]]

    # -------------------------------------------------------------------- queries
    print("\n== Queries: schema ==")
    seen: set[str] = set()
    for q in queries:
        for key in ("id", "group", "query", "expected", "expect", "predicted_winner", "purpose", "in_report"):
            if key not in q:
                report.error(f"query {q.get('id')}: missing '{key}'")
        if q["id"] in seen:
            report.error(f"duplicate query id {q['id']}")
        seen.add(q["id"])
        for doc_id in q["expected"]:
            if doc_id not in by_id:
                report.error(f"query {q['id']}: expected document {doc_id} does not exist")
    in_report = [q["id"] for q in queries if q["in_report"]]
    print(f"   {len(queries)} queries, {len(in_report)} marked for the report: {', '.join(in_report)}")
    if not 5 <= len(in_report) <= 10:
        report.warn("the IWS asks for 5-10 report queries")

    # ---------------------------------------------------------- per-query checks
    print("\n== Queries: planted features ==")
    for q in queries:
        qid, text, group = q["id"], q["query"], q["group"]
        filters = q.get("filters", {})
        pool = [i for i in by_id if passes_filters(by_id[i], filters)]
        words = content_tokens(text)
        filt = f"  filters={filters}" if filters else ""
        print(f"\n[{qid}] {group:<10} “{text}”{filt}  expected={q['expected']}")

        if q["expect"] == "validation_error":
            if text.strip():
                report.error(f"{qid}: expected an empty query")
            else:
                report.ok("empty query (the engine must reject it)")
            continue

        correction = corrector.correct(text)
        changes = {w.original: list(w.replacements) for w in correction.words if w.kind in ("typo", "prefix")}
        if changes:
            report.info(f"the corrector would search for: {list(correction.search_terms)}  (changed: {changes})")

        # Which documents share content words with the query (a preview of BM25 candidates)
        shared = {i: sorted(set(words) & doc_tokens[i]) for i in pool}
        shared = {i: s for i, s in shared.items() if s}
        if shared:
            report.info("documents sharing content words: " +
                        "; ".join(f"#{i} {s}" for i, s in sorted(shared.items())))
        else:
            report.info("no document (within the filter) shares a content word with the query")

        if group == "exact" or (group in ("ambiguity", "filter", "edge") and q["expected"] and q["expect"] == "ranked"):
            for doc_id in q["expected"]:
                missing = [w for w in words if w not in doc_tokens[doc_id]]
                if missing:
                    report.error(f"{qid}: document #{doc_id} lacks the exact term(s) {missing}")
                else:
                    report.ok(f"#{doc_id} contains all exact terms {words}")

        if group == "mixed":
            for doc_id in q["expected"]:
                exact = sorted(set(words) & doc_tokens[doc_id])
                meaning = sorted(set(words) - doc_tokens[doc_id])
                report.ok(f"#{doc_id}: exact part {exact}, meaning-only part {meaning}")
                if not exact:
                    report.error(f"{qid}: no exact word shared with #{doc_id}")

        if group == "ambiguity" and not filters:
            for w in words:
                holders = docs_with(w)
                if sorted(holders) != sorted(q["expected"]):
                    report.error(f"{qid}: '{w}' is in documents {holders}, planned {q['expected']}")
                else:
                    report.ok(f"'{w}' appears exactly in documents {holders}")

        if group == "filter" and q["expected"]:
            outside = [i for i in docs_with(words[0]) if i not in pool]
            report.ok(f"filter keeps {sorted(pool)}; documents with '{words[0]}' removed by it: {outside}")

        if group == "semantic":
            for doc_id in q["expected"]:
                overlap = sorted(set(words) & doc_tokens[doc_id])
                if overlap:
                    report.error(f"{qid}: paraphrase shares {overlap} with its target #{doc_id}")
                else:
                    report.ok(f"no content word shared with target #{doc_id}")
            traps = {i: s for i, s in shared.items() if i not in q["expected"]}
            if traps:
                report.info("BM25 traps (other documents with query words): " +
                            "; ".join(f"#{i} {s}" for i, s in sorted(traps.items())))

        for typo in q.get("typos", []):
            typed, meant, edits = typo["typed"], typo["meant"], typo["edits"]
            distance = levenshtein(typed, meant)
            if distance != edits:
                report.error(f"{qid}: levenshtein('{typed}', '{meant}') = {distance}, planned {edits}")
            if meant not in vocab:
                report.error(f"{qid}: intended word '{meant}' is not in the vocabulary")
            for doc_id in q["expected"]:
                if meant not in doc_tokens[doc_id]:
                    report.error(f"{qid}: intended word '{meant}' is not in document #{doc_id}")
            fix = corrector.fix_word(typed)
            if typo.get("real_word"):
                if fix.kind == "exact":
                    report.ok(f"'{typed}' is a library word (in {docs_with(typed)}), "
                              f"so the fallback will NOT fire: limitation demonstrated")
                elif fix.kind == "real_word":
                    report.ok(f"'{typed}' is a correct English word (dictionary), "
                              f"so the fallback will NOT fire: limitation demonstrated")
                else:
                    report.error(f"{qid}: '{typed}' should be a real word for this test, got {fix.kind}")
                continue
            if typed in vocab:
                report.error(f"{qid}: typo '{typed}' is a real vocabulary word")
                continue
            limit = max_distance(typed)
            if edits <= limit:
                if fix.kind == "typo" and fix.replacements == (meant,):
                    report.ok(f"fallback: '{typed}' -> '{meant}' (distance {fix.distance}, limit {limit})")
                else:
                    report.error(f"{qid}: corrector gives {fix.kind} {fix.replacements} for '{typed}', not '{meant}'")
            elif fix.kind == "unknown":
                report.ok(f"fallback: no word within {limit} edits of '{typed}', as planned "
                          f"(real distance {distance}); only semantic search can help")
            else:
                report.warn(f"{qid}: '{typed}' is beyond its target but the corrector gives "
                            f"{fix.kind} {fix.replacements}")

        for phrase in q.get("highlight", []):
            for doc_id in q["expected"]:
                doc = by_id[doc_id]
                hits = (doc["title"] + " " + doc["text"]).lower().count(phrase.lower())
                if hits:
                    report.ok(f"substring '{phrase}' occurs {hits}x in #{doc_id}")
                else:
                    report.error(f"{qid}: substring '{phrase}' not found in #{doc_id}")

        if q["expect"] == "no_good_match":
            after = {i: sorted(set(correction.search_terms) & doc_tokens[i]) for i in pool}
            after = {i: s for i, s in after.items() if s}
            if after:
                report.error(f"{qid}: planned 'no good match' but after correction documents match: {after}")
            else:
                report.ok("no document in the filter matches, even after correction: BM25 will score 0")

        if q["expect"] == "same_as":
            a, b = tokenize(text), tokenize(q["same_as_query"])
            if a == b:
                report.ok(f"“{text}” and “{q['same_as_query']}” tokenize identically: {a}")
            else:
                report.error(f"{qid}: tokens differ: {a} vs {b}")

        if q["expect"] == "pagination":
            need = q["page_size"] * q["pages"]
            report.info(f"needs {need} results; BM25 can match only {len(shared)} documents, "
                        f"semantic and hybrid rank every document above the threshold")

    # -------------------------------------------------------------------- summary
    print("\n== Summary ==")
    print(f"   {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
