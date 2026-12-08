"""REST API tests: shapes, paging, filters, errors and the loading/error states.

They use the fast fake engine; one test at the end uses the real model.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from library_search.config import Settings


@pytest.fixture(scope="module")
def client(fake_engine):
    with TestClient(create_app(fake_engine)) as c:
        yield c


def ids(body: dict) -> list[int]:
    return [h["id"] for h in body["hits"]]


# ----------------------------------------------------------------------- health
def test_health_reports_ready_engine(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ready" and body["detail"] is None
    assert body["documents"] == 15
    assert body["engine"]["rrf_k"] == 60 and body["engine"]["qdrant"].startswith("embedded")


def test_docs_and_schema_are_served(client):
    assert client.get("/api/docs").status_code == 200
    paths = client.get("/api/openapi.json").json()["paths"]
    assert {"/api/search", "/api/compare", "/api/documents/{doc_id}", "/api/evaluation"} <= set(paths)


# ----------------------------------------------------------------------- search
def test_search_returns_hits_with_highlights_and_explain(client):
    r = client.get("/api/search", params={"q": "NLP-305"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "hybrid" and body["page"] == 1 and body["page_size"] == 10
    assert ids(body)[0] == 14
    first = body["hits"][0]
    assert first["rank"] == 1 and first["highlight"]["literal_match"]
    assert set(first["explain"]) == {"bm25_rank", "bm25_score", "semantic_rank", "semantic_score", "rrf_manual"}
    assert body["took_ms"] >= 0


def test_highlight_spans_point_at_the_query_in_snippets(client):
    body = client.get("/api/search", params={"q": "photo", "mode": "bm25"}).json()
    hit = body["hits"][0]
    assert hit["id"] == 1
    for snippet in hit["highlight"]["snippets"]:
        for span in snippet["spans"]:
            assert snippet["text"][span["start"]:span["end"]].lower().startswith("photo")


@pytest.mark.parametrize("mode", ["hybrid", "bm25", "semantic"])
def test_pages_follow_each_other(client, mode):
    params = {"q": "the and of a novel published history science", "mode": mode, "page_size": 2}
    first = client.get("/api/search", params=params).json()
    assert first["total"] > 2
    second = client.get("/api/search", params={**params, "page": 2}).json()
    assert first["has_next"] and not first["has_previous"] and second["has_previous"]
    assert first["pages"] == -(-first["total"] // 2)
    assert not set(ids(first)) & set(ids(second))
    assert [h["rank"] for h in second["hits"]] == [3, 4][:len(second["hits"])]


def test_filters_are_applied(client):
    body = client.get("/api/search", params={"q": "python", "category": "Science"}).json()
    assert body["filters"]["category"] == "science"
    assert ids(body) == [4]
    body = client.get("/api/search", params={"q": "python", "year_from": 2020}).json()
    assert all(h["year"] >= 2020 for h in body["hits"]) and 15 in ids(body)


def test_empty_category_means_all(client):
    body = client.get("/api/search", params={"q": "python", "category": ""}).json()
    assert body["filters"]["category"] is None and {4, 15} <= set(ids(body))


def test_typo_gives_did_you_mean(client):
    body = client.get("/api/search", params={"q": "Gutenburg printing pres", "mode": "bm25"}).json()
    assert body["correction"]["suggestion"] == "gutenberg printing press"
    assert ids(body)[0] == 11
    kinds = {w["original"]: w["kind"] for w in body["correction"]["words"]}
    assert kinds["gutenburg"] == "typo"


def test_prefix_expansion_is_reported(client):
    body = client.get("/api/search", params={"q": "photo"}).json()
    assert body["correction"]["expansions"] == {"photo": ["photosynthesis"]}


def test_no_good_match_and_page_past_end_are_messages_not_errors(client):
    body = client.get("/api/search", params={"q": "python", "category": "literature"}).json()
    assert body["total"] == 0 and body["no_good_match"] and body["pages"] == 0
    assert "Try removing some filters" in body["message"]
    body = client.get("/api/search", params={"q": "python", "page": 40}).json()
    assert body["hits"] == [] and body["message"] == "This page is past the last result."


@pytest.mark.parametrize("params, message", [
    ({"q": "   "}, "Please type something to search for."),
    ({}, "Please type something to search for."),
    ({"q": "x" * 301}, "too long"),
    ({"q": "python", "mode": "fuzzy"}, "mode:"),
    ({"q": "python", "page": 0}, "page:"),
    ({"q": "python", "page_size": 51}, "page_size:"),
    ({"q": "python", "category": "poetry"}, "Unknown category 'poetry'"),
    ({"q": "python", "year_from": 2020, "year_to": 2010}, "year_from must not be after year_to"),
    ({"q": "python", "year_from": "soon"}, "year_from:"),
])
def test_bad_requests_get_one_readable_message(client, params, message):
    r = client.get("/api/search", params=params)
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert isinstance(detail, str) and message in detail


# ---------------------------------------------------------------------- compare
def test_compare_runs_all_three_modes(client):
    body = client.get("/api/compare", params={"q": "Frankenstien", "limit": 3}).json()
    assert body["query"] == "Frankenstien"
    for mode in ("bm25", "semantic", "hybrid"):
        assert body[mode]["mode"] == mode and len(body[mode]["hits"]) <= 3
    assert ids(body["bm25"])[0] == 7


# -------------------------------------------------------------------- documents
def test_document_list(client):
    body = client.get("/api/documents").json()
    assert [d["id"] for d in body] == list(range(1, 16))
    assert {"id", "title", "category", "year", "words"} == set(body[0])


def test_document_with_and_without_highlight(client):
    plain = client.get("/api/documents/7").json()
    assert plain["title"].startswith("Frankenstein") and plain["highlight"] is None
    marked = client.get("/api/documents/7", params={"q": "Modern Prometheus"}).json()
    title = marked["title"]
    assert [title[s["start"]:s["end"]] for s in marked["highlight"]["title_spans"]] == ["Modern Prometheus"]
    text = marked["text"]
    assert all(text[s["start"]:s["end"]].lower() in {"modern prometheus", "modern", "prometheus"}
               for s in marked["highlight"]["text_spans"])


def test_unknown_document_is_404(client):
    r = client.get("/api/documents/99")
    assert r.status_code == 404 and r.json() == {"detail": "Document 99 does not exist."}


def test_facets(client):
    body = client.get("/api/facets").json()
    assert body["documents"] == 15 and (body["year_min"], body["year_max"]) == (2012, 2025)
    assert {c["name"]: c["count"] for c in body["categories"]} == {
        "courses": 2, "history": 4, "literature": 4, "science": 5}


# ------------------------------------------------------------------- evaluation
def test_evaluation_shape_and_cache(client):
    first = client.get("/api/evaluation").json()
    assert set(first["summary_all"]) == {"bm25", "semantic", "hybrid"}
    assert first["predictions_total"] == len(first["queries"]) > 0
    assert {c["id"] for c in first["checks"]} >= {"H1", "I1", "G1"}
    checks = {c["id"]: c for c in first["checks"]}
    assert checks["F2"]["filters"] == {"category": "literature", "year_from": None, "year_to": None}
    assert all(set(q["methods"]) == {"bm25", "semantic", "hybrid"} for q in first["queries"])
    second = client.get("/api/evaluation").json()
    assert second["took_ms"] == first["took_ms"]   # served from the cache


# -------------------------------------------------------- loading / error states
def test_while_loading_search_answers_503_and_health_says_starting(fake_engine):
    app = create_app(settings=fake_engine.settings, build_on_startup=False)
    with TestClient(app) as c:
        assert c.get("/api/health").json()["status"] == "starting"
        r = c.get("/api/search", params={"q": "python"})
        assert r.status_code == 503 and "still loading" in r.json()["detail"]
        assert r.headers["retry-after"] == "5"


def test_build_failure_is_reported(fake_engine, monkeypatch):
    monkeypatch.setattr("api.service.RETRY_SECONDS", 0)
    tries = []

    def broken():
        tries.append(1)
        raise ConnectionError("connection refused")

    settings = Settings(qdrant_url="http://localhost:6333")
    app = create_app(settings=settings, engine_factory=broken, background=False)
    with TestClient(app) as c:
        health = c.get("/api/health").json()
        assert health["status"] == "error"
        assert "Could not reach the Qdrant server at http://localhost:6333" in health["detail"]
        assert health["engine"]["qdrant"] == "server at http://localhost:6333"
        r = c.get("/api/facets")
        assert r.status_code == 503 and "connection refused" in r.json()["detail"]
    assert len(tries) == 6            # a Qdrant server gets several tries before the error


def test_a_qdrant_server_that_starts_late_is_waited_for(fake_engine, monkeypatch):
    monkeypatch.setattr("api.service.RETRY_SECONDS", 0)
    tries = []

    def starts_late():
        tries.append(1)
        if len(tries) < 3:
            raise ConnectionError("connection refused")
        return fake_engine

    settings = Settings(qdrant_url="http://qdrant:6333")
    with TestClient(create_app(settings=settings, engine_factory=starts_late, background=False)) as c:
        assert c.get("/api/health").json()["status"] == "ready"
    assert len(tries) == 3


def test_engine_is_built_on_startup(fake_engine):
    app = create_app(settings=fake_engine.settings, engine_factory=lambda: fake_engine, background=False)
    with TestClient(app) as c:
        assert c.get("/api/health").json()["status"] == "ready"
        assert c.get("/api/search", params={"q": "python"}).status_code == 200


def test_cors_allows_the_dev_frontend(client):
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


# ------------------------------------------------------------- with the real model
@pytest.mark.model
def test_real_evaluation_endpoint_matches_the_report(real_engine):
    with TestClient(create_app(real_engine)) as c:
        body = c.get("/api/evaluation").json()
    assert body["summary_all"]["hybrid"]["hit_at_3"] == 1.0
    assert body["predictions_correct"] == 21 and body["predictions_total"] == 24
    assert all(check["passed"] for check in body["checks"])
