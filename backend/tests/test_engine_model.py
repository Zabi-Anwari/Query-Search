"""End-to-end checks with the real all-MiniLM-L6-v2 model.

These cover behaviour that must hold for the web app (filters, no-match handling,
paging, highlighting). Which method *wins* each query is not asserted one by one:
the last test only checks the totals that the notebook and the README report.
"""

import pytest

from library_search.evaluation import evaluate, summarize
from library_search.search import Filters

pytestmark = pytest.mark.model


def top_ids(response, n=3):
    return [h.document.id for h in response.hits[:n]]


@pytest.mark.parametrize("qid", ["A1", "A2", "A3", "A4"])
def test_exact_terms_rank_first_in_bm25_and_hybrid(real_engine, queries, qid):
    q = queries[qid]
    for mode in ("bm25", "hybrid"):
        assert top_ids(real_engine.search(q.query, mode=mode), 1) == list(q.expected), mode


@pytest.mark.parametrize("qid", ["C1", "C2", "C3"])
def test_typos_are_fixed_and_found(real_engine, queries, qid):
    q = queries[qid]
    response = real_engine.search(q.query, mode="hybrid")
    assert response.correction.suggestion is not None
    assert top_ids(response, 1) == list(q.expected)


@pytest.mark.parametrize("qid", ["B1", "B2", "B3", "B4", "C5", "C6", "H1"])
def test_real_english_words_get_no_did_you_mean(real_engine, queries, qid):
    # the model's vocabulary acts as a dictionary: "bug", "lending", "cake"… are real words
    response = real_engine.search(queries[qid].query, mode="hybrid")
    assert response.correction.suggestion is None, response.correction.typo_fixes


def test_real_word_typo_still_finds_apollo_through_the_other_word(real_engine, queries):
    assert 13 in top_ids(real_engine.search(queries["C5"].query, mode="hybrid"))


@pytest.mark.parametrize("qid", ["E2", "E3", "F1"])
def test_filters_pick_the_right_document(real_engine, queries, qid):
    q = queries[qid]
    response = real_engine.search(q.query, mode="hybrid", filters=q.filters)
    assert top_ids(response, 1) == list(q.expected)
    assert all(Filters.from_dict(q.filters).allows(h.document) for h in response.hits)


NO_MATCH_REASONS = {
    "F2": {"bm25": "with these filters", "semantic": "with these filters", "hybrid": "with these filters"},
    "H1": {"bm25": "None of the words", "semantic": "close enough in meaning",
           "hybrid": "No text contains the words"},
    "I2": {"bm25": "very common words", "semantic": "close enough in meaning", "hybrid": "very common words"},
}


@pytest.mark.parametrize("qid", ["F2", "H1", "I2"])
@pytest.mark.parametrize("mode", ["bm25", "semantic", "hybrid"])
def test_no_good_match(real_engine, queries, qid, mode):
    q = queries[qid]
    response = real_engine.search(q.query, mode=mode, filters=q.filters)
    assert response.no_good_match, [(h.document.id, round(h.score, 3)) for h in response.hits]
    assert NO_MATCH_REASONS[qid][mode] in response.message, response.message


def test_case_does_not_matter(real_engine, queries):
    q = queries["I3"]
    for mode in ("bm25", "semantic", "hybrid"):
        a = real_engine.search(q.query, mode=mode)
        b = real_engine.search(q.same_as_query, mode=mode)
        assert [(h.document.id, round(h.score, 5)) for h in a.hits] == [(h.document.id, round(h.score, 5)) for h in b.hits]


def test_en_dash_query_finds_the_caucus_race(real_engine, queries):
    assert top_ids(real_engine.search(queries["I4"].query, mode="bm25"), 1) == [8]


def test_partial_word_is_found_and_highlighted(real_engine, queries):
    response = real_engine.search(queries["J1"].query, mode="hybrid")
    assert 1 in top_ids(response)
    hit = next(h for h in response.hits if h.document.id == 1)
    assert hit.highlight.literal_match


def test_phrase_highlight(real_engine, queries):
    response = real_engine.search(queries["J2"].query, mode="hybrid")
    hit = response.hits[0]
    assert hit.document.id == 7
    title = hit.document.title
    assert [title[s.start:s.end] for s in hit.highlight.title_spans] == ["Modern Prometheus"]


def test_hybrid_paging_with_real_model(real_engine, queries):
    q = queries["G1"]
    seen = []
    total = None
    for page in range(q.pages):
        response = real_engine.search(q.query, mode="hybrid", offset=page * q.page_size, limit=q.page_size)
        total = response.total if total is None else total
        assert response.total == total
        seen.extend(h.document.id for h in response.hits)
    assert len(seen) == len(set(seen))
    assert len(seen) == min(total, q.page_size * q.pages)


def test_evaluation_matches_the_report(real_engine, queries):
    results = evaluate(real_engine, list(queries.values()))
    ranked = [r for r in results if r.methods and r.query.expected]
    assert summarize(results)["hybrid"]["hit@3"] == 1.0
    assert sum(r.prediction_ok is True for r in ranked) == 21 and len(ranked) == 24
    assert all(r.passed for r in results if r.passed is not None)
