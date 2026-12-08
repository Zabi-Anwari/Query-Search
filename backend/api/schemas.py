"""Response models of the REST API, and converters from the engine's dataclasses.

The models are the API contract: FastAPI validates every response against them
and publishes them in the OpenAPI schema (/api/openapi.json), from which the web
app's TypeScript types are written.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field

from library_search.config import Settings
from library_search.data import Document
from library_search.evaluation import METHODS, QueryResult, summarize
from library_search.fuzzy import QueryCorrection
from library_search.highlight import Highlight, Snippet, Span
from library_search.search import Filters, Hit, SearchResponse

Mode = Literal["hybrid", "bm25", "semantic"]


class ErrorOut(BaseModel):
    detail: str = Field(description="A message that can be shown to the user as it is")


# ------------------------------------------------------------------ highlighting
class SpanOut(BaseModel):
    start: int
    end: int = Field(description="exclusive")


class SnippetOut(BaseModel):
    text: str
    spans: list[SpanOut] = Field(description="positions inside this snippet's text")
    starts_mid: bool = Field(description="the snippet was cut on the left: show an ellipsis")
    ends_mid: bool = Field(description="the snippet was cut on the right: show an ellipsis")


class HighlightOut(BaseModel):
    literal_match: bool = Field(description="false when the document was found by meaning only")
    matched_terms: list[str]
    title_spans: list[SpanOut]
    snippets: list[SnippetOut]


# ------------------------------------------------------------------------ search
class ExplainOut(BaseModel):
    """Why a result is where it is. Hybrid fills every field; BM25 and semantic only their score."""
    bm25_rank: int | None = None
    bm25_score: float | None = None
    semantic_rank: int | None = None
    semantic_score: float | None = None
    rrf_manual: float | None = Field(None, description="the fused score re-computed by our own RRF")


class HitOut(BaseModel):
    rank: int = Field(description="position in the whole result list, from 1")
    score: float = Field(description="BM25 score, cosine similarity or RRF score, depending on the mode")
    id: int
    title: str
    category: str
    year: int
    highlight: HighlightOut
    explain: ExplainOut


class WordFixOut(BaseModel):
    original: str
    kind: str = Field(description="exact | prefix | real_word | typo | unknown | stopword")
    replacements: list[str] = Field(description="the words actually searched for")
    distance: int | None = Field(description="edit distance, for typos")


class CorrectionOut(BaseModel):
    suggestion: str | None = Field(description="“Did you mean …?” query; only set when a typo was fixed")
    corrected_text: str
    search_terms: list[str] = Field(description="what BM25 searched for")
    expansions: dict[str, list[str]] = Field(description="prefix expansions, e.g. photo → photosynthesis")
    words: list[WordFixOut]


class FiltersOut(BaseModel):
    category: str | None
    year_from: int | None
    year_to: int | None


class SearchOut(BaseModel):
    query: str
    mode: Mode
    filters: FiltersOut
    total: int = Field(description="number of relevant documents for this query and these filters")
    page: int
    page_size: int
    pages: int
    has_next: bool
    has_previous: bool
    no_good_match: bool
    message: str | None = Field(description="a note for the user, e.g. no good match or page past the end")
    took_ms: float
    correction: CorrectionOut
    hits: list[HitOut]


class CompareOut(BaseModel):
    query: str
    bm25: SearchOut
    semantic: SearchOut
    hybrid: SearchOut


# --------------------------------------------------------------------- documents
class DocumentSummaryOut(BaseModel):
    id: int
    title: str
    category: str
    year: int
    words: int


class DocumentHighlightOut(BaseModel):
    literal_match: bool
    matched_terms: list[str]
    title_spans: list[SpanOut]
    text_spans: list[SpanOut]


class DocumentOut(DocumentSummaryOut):
    text: str
    highlight: DocumentHighlightOut | None = Field(description="set when the request has a query (q)")


class CategoryCount(BaseModel):
    name: str
    count: int


class FacetsOut(BaseModel):
    documents: int
    categories: list[CategoryCount]
    year_min: int
    year_max: int


# -------------------------------------------------------------------- evaluation
class MetricOut(BaseModel):
    queries: int
    hit_at_3: float
    mrr: float


class MethodEvalOut(BaseModel):
    top: list[int]
    scores: list[float]
    rank: int | None = Field(description="rank of the first expected document (all of them for E1), from 1")
    hit_at_3: bool
    reciprocal_rank: float
    no_good_match: bool


class QueryEvalOut(BaseModel):
    id: str
    group: str
    query: str
    purpose: str
    expected: list[int]
    predicted_winner: str
    in_report: bool
    filters: FiltersOut
    winners: list[str]
    prediction_ok: bool | None
    methods: dict[str, MethodEvalOut]


class CheckOut(BaseModel):
    id: str
    group: str
    query: str
    purpose: str
    filters: FiltersOut
    passed: bool
    note: str


class EvaluationOut(BaseModel):
    model: str
    semantic_threshold: float
    rrf_k: int
    summary_all: dict[str, MetricOut]
    summary_report: dict[str, MetricOut]
    predictions_correct: int
    predictions_total: int
    queries: list[QueryEvalOut] = Field(description="queries with an expected document")
    checks: list[CheckOut] = Field(description="behaviour checks: no match, paging, validation, case")
    took_ms: float


# ------------------------------------------------------------------------ health
class EngineInfo(BaseModel):
    model: str
    qdrant: str
    bm25_k1: float
    bm25_b: float
    rrf_k: int
    semantic_threshold: float


class HealthOut(BaseModel):
    status: Literal["starting", "ready", "error"]
    detail: str | None
    version: str
    documents: int
    build_seconds: float | None
    engine: EngineInfo


# =================================================================== converters
def _spans(spans: tuple[Span, ...] | list[Span]) -> list[SpanOut]:
    return [SpanOut(start=s.start, end=s.end) for s in spans]


def _snippet(s: Snippet) -> SnippetOut:
    return SnippetOut(text=s.text, spans=_spans(s.spans), starts_mid=s.starts_mid, ends_mid=s.ends_mid)


def highlight_out(h: Highlight) -> HighlightOut:
    return HighlightOut(literal_match=h.literal_match, matched_terms=list(h.matched_terms),
                        title_spans=_spans(h.title_spans), snippets=[_snippet(s) for s in h.snippets])


def filters_out(f: Filters | dict) -> FiltersOut:
    f = f if isinstance(f, Filters) else Filters.from_dict(f)
    return FiltersOut(category=f.category, year_from=f.year_from, year_to=f.year_to)


def correction_out(c: QueryCorrection) -> CorrectionOut:
    return CorrectionOut(
        suggestion=c.suggestion, corrected_text=c.corrected_text, search_terms=list(c.search_terms),
        expansions={word: list(found) for word, found in c.expansions.items()},
        words=[WordFixOut(original=w.original, kind=w.kind, replacements=list(w.replacements), distance=w.distance)
               for w in c.words],
    )


def hit_out(h: Hit) -> HitOut:
    d = h.document
    return HitOut(rank=h.rank, score=h.score, id=d.id, title=d.title, category=d.category, year=d.year,
                  highlight=highlight_out(h.highlight), explain=ExplainOut(**h.explain))


def search_out(r: SearchResponse, page: int, took_ms: float) -> SearchOut:
    return SearchOut(
        query=r.query, mode=r.mode, filters=filters_out(r.filters), total=r.total,
        page=page, page_size=r.limit, pages=math.ceil(r.total / r.limit) if r.total else 0,
        has_next=r.has_next, has_previous=page > 1, no_good_match=r.no_good_match, message=r.message,
        took_ms=round(took_ms, 1), correction=correction_out(r.correction), hits=[hit_out(h) for h in r.hits],
    )


def summary_out(d: Document) -> DocumentSummaryOut:
    return DocumentSummaryOut(id=d.id, title=d.title, category=d.category, year=d.year, words=len(d.text.split()))


def document_out(d: Document, h: Highlight | None) -> DocumentOut:
    highlight = None
    if h is not None:
        highlight = DocumentHighlightOut(literal_match=h.literal_match, matched_terms=list(h.matched_terms),
                                         title_spans=_spans(h.title_spans), text_spans=_spans(h.text_spans))
    return DocumentOut(**summary_out(d).model_dump(), text=d.text, highlight=highlight)


def facets_out(facets: dict) -> FacetsOut:
    return FacetsOut(documents=facets["documents"], year_min=facets["year_min"], year_max=facets["year_max"],
                     categories=[CategoryCount(name=k, count=v) for k, v in facets["categories"].items()])


def _metrics(summary: dict[str, dict[str, float]]) -> dict[str, MetricOut]:
    return {m: MetricOut(queries=int(s["queries"]), hit_at_3=s["hit@3"], mrr=s["MRR"]) for m, s in summary.items()}


def evaluation_out(results: list[QueryResult], settings: Settings, seconds: float) -> EvaluationOut:
    ranked = [r for r in results if r.methods and r.query.expected]
    queries = [
        QueryEvalOut(
            id=r.query.id, group=r.query.group, query=r.query.query, purpose=r.query.purpose,
            expected=list(r.query.expected), predicted_winner=r.query.predicted_winner,
            in_report=r.query.in_report, filters=filters_out(r.query.filters),
            winners=[m for m in METHODS if m in r.winners], prediction_ok=r.prediction_ok,
            methods={m: MethodEvalOut(top=res.top, scores=res.scores, rank=res.rank, hit_at_3=res.hit_at_3,
                                      reciprocal_rank=res.reciprocal_rank, no_good_match=res.no_good_match)
                     for m, res in r.methods.items()},
        )
        for r in ranked
    ]
    checks = [CheckOut(id=r.query.id, group=r.query.group, query=r.query.query, purpose=r.query.purpose,
                       filters=filters_out(r.query.filters), passed=bool(r.passed), note=r.note)
              for r in results if r.passed is not None]
    return EvaluationOut(
        model=settings.model_name, semantic_threshold=settings.semantic_threshold, rrf_k=settings.rrf_k,
        summary_all=_metrics(summarize(results)), summary_report=_metrics(summarize(results, only_report=True)),
        predictions_correct=sum(r.prediction_ok is True for r in ranked), predictions_total=len(ranked),
        queries=queries, checks=checks, took_ms=round(seconds * 1000, 1),
    )
