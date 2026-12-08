"""Search mechanics with the fast fake embedder: validation, filters, paging, fusion."""

import pytest

from library_search.rrf import rrf_contribution
from library_search.search import Filters, QueryError


@pytest.mark.parametrize("bad", ["", "   ", None])
def test_empty_query_is_rejected(fake_engine, bad):
    with pytest.raises(QueryError):
        fake_engine.search(bad)


@pytest.mark.parametrize("kwargs", [{"mode": "magic"}, {"offset": -1}, {"limit": 0}, {"limit": 500}])
def test_bad_parameters_are_rejected(fake_engine, kwargs):
    with pytest.raises(QueryError):
        fake_engine.search("python", **kwargs)


def test_too_long_query_is_rejected(fake_engine):
    with pytest.raises(QueryError):
        fake_engine.search("word " * 100)


@pytest.mark.parametrize("mode", ["bm25", "semantic", "hybrid"])
def test_category_filter(fake_engine, mode):
    response = fake_engine.search("python", mode=mode, filters={"category": "science"}, min_score=None)
    assert response.hits
    assert {h.document.category for h in response.hits} == {"science"}


@pytest.mark.parametrize("mode", ["bm25", "semantic", "hybrid"])
def test_year_filter(fake_engine, mode):
    response = fake_engine.search("space", mode=mode, filters=Filters(year_from=2020, year_to=2024), min_score=None)
    assert response.hits
    assert all(2020 <= h.document.year <= 2024 for h in response.hits)
    assert 13 not in [h.document.id for h in response.hits]   # Apollo, 2019


@pytest.mark.parametrize("mode", ["semantic", "hybrid"])
def test_pages_have_no_duplicates_and_no_gaps(fake_engine, mode):
    full = fake_engine.search("history of science", mode=mode, limit=15, min_score=None)
    assert full.total == 15
    paged = []
    for page in range(5):
        response = fake_engine.search("history of science", mode=mode, offset=page * 3, limit=3, min_score=None)
        assert response.total == full.total
        assert response.has_next == (page < 4)
        assert [h.rank for h in response.hits] == [page * 3 + i for i in (1, 2, 3)]
        paged.extend(h.document.id for h in response.hits)
    assert paged == [h.document.id for h in full.hits]


def test_bm25_total_counts_only_matching_documents(fake_engine):
    response = fake_engine.search("python", mode="bm25")
    assert response.total == 2
    assert {h.document.id for h in response.hits} == {4, 15}
    assert not response.has_next


def test_bm25_scores_from_qdrant_equal_our_bm25(fake_engine):
    response = fake_engine.search("Gutenberg printing press", mode="bm25", limit=5)
    terms = list(response.correction.search_terms)
    for hit in response.hits:
        assert hit.score == pytest.approx(fake_engine.bm25.score(terms, hit.document.id), rel=1e-5)


def test_hybrid_scores_equal_hand_written_rrf(fake_engine):
    response = fake_engine.search("black hole radiation", mode="hybrid", limit=5, min_score=None)
    for hit in response.hits:
        assert hit.score == pytest.approx(hit.explain["rrf_manual"], rel=1e-6)
    top = response.hits[0].explain
    expected = sum(rrf_contribution(r - 1, 60) for r in (top["bm25_rank"], top["semantic_rank"]) if r)
    assert response.hits[0].score == pytest.approx(expected, rel=1e-6)


def test_stopword_query_has_no_bm25_match(fake_engine):
    response = fake_engine.search("the and of", mode="bm25")
    assert response.no_good_match
    assert response.message == ("“the and of” has only very common words, which keyword search skips. "
                                "Add a word that says what you are looking for.")


@pytest.mark.parametrize("query, mode, says", [
    ("!!!", "bm25", "has no words to search for"),
    ("xyzzy", "bm25", "None of the words in “xyzzy” appear in the library."),
])
def test_no_match_messages_say_why(fake_engine, query, mode, says):
    response = fake_engine.search(query, mode=mode)
    assert response.total == 0 and says in response.message


def test_accented_query_finds_and_marks_the_plain_spelling(fake_engine):
    response = fake_engine.search("Rūmī", mode="bm25")
    top = response.hits[0]
    assert top.document.title.startswith("Rumi")
    assert response.correction.search_terms == ("rumi",) and response.correction.suggestion is None
    assert top.highlight.title_spans and top.highlight.literal_match


def test_filter_that_removes_every_match_says_so(fake_engine):
    response = fake_engine.search("programming", mode="bm25", filters={"category": "literature"})
    assert response.no_good_match
    assert "filters" in response.message


def test_page_past_the_end(fake_engine):
    response = fake_engine.search("python", mode="bm25", offset=10, limit=5)
    assert response.hits == [] and response.total == 2
    assert response.message == "This page is past the last result."


def test_typo_is_corrected_for_bm25_and_hybrid(fake_engine):
    for mode in ("bm25", "hybrid"):
        response = fake_engine.search("Gutenburg printing pres", mode=mode, min_score=None)
        assert response.correction.suggestion == "gutenberg printing press"
        assert response.hits[0].document.id == 11


def test_highlights_point_at_real_text(fake_engine):
    response = fake_engine.search("photo", mode="bm25")
    hit = response.hits[0]
    assert hit.document.id == 1
    assert hit.highlight.literal_match
    text = hit.document.text
    assert all(text[s.start:s.end].lower().startswith("photo") for s in hit.highlight.text_spans)


def test_compare_runs_all_modes(fake_engine):
    results = fake_engine.compare("CRISPR", min_score=None)
    assert set(results) == {"bm25", "semantic", "hybrid"}
    assert results["bm25"].hits[0].document.id == 2


def test_document_view_highlights(fake_engine):
    doc, highlight = fake_engine.document(7, "Modern Prometheus")
    assert doc.id == 7
    assert len(highlight.title_spans) == 1
    assert fake_engine.document(7)[1] is None


def test_facets(fake_engine):
    facets = fake_engine.facets()
    assert facets["documents"] == 15
    assert facets["categories"] == {"courses": 2, "history": 4, "literature": 4, "science": 5}
    assert (facets["year_min"], facets["year_max"]) == (2012, 2025)
