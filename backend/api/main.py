"""FastAPI application: the search engine as a REST API.

Endpoints (all under /api):

    GET /health                 is the engine ready? which model, which Qdrant?
    GET /search                 search one mode, with filters and pagination
    GET /compare                the same query in BM25, semantic and hybrid
    GET /documents              every document (id, title, category, year)
    GET /documents/{id}         one document, highlighted for an optional query
    GET /facets                 categories with counts, year range
    GET /evaluation             the query test suite: hit@3, MRR, per-query tables

Everything else is the web app (``frontend/dist``) when it is built, see ``web.py``.

Every error has the same shape, ``{"detail": "message for the user"}``:
422 for a bad request, 404 for an unknown document, 503 while the index loads.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path as FilePath
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from library_search.config import Settings
from library_search.search import MAX_PAGE_SIZE, MAX_QUERY_LENGTH, Filters, QueryError, SearchEngine
from library_search.store import is_remote

from . import __version__
from .schemas import (
    CompareOut,
    DocumentOut,
    DocumentSummaryOut,
    EngineInfo,
    ErrorOut,
    EvaluationOut,
    FacetsOut,
    HealthOut,
    Mode,
    SearchOut,
    document_out,
    evaluation_out,
    facets_out,
    search_out,
    summary_out,
)
from .service import EngineService, EngineUnavailable
from .web import mount_web_app, web_dist_from_env

DEFAULT_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
ERRORS = {422: {"model": ErrorOut}, 503: {"model": ErrorOut}}

router = APIRouter(prefix="/api")


def get_service(request: Request) -> EngineService:
    return request.app.state.service


# ----------------------------------------------------------------- parameters
def search_filters(
    service: EngineService,
    category: str | None,
    year_from: int | None,
    year_to: int | None,
) -> Filters:
    """Filters from query parameters; an empty category means "all"."""
    category = (category or "").strip().lower() or None
    if category is not None:
        known = sorted({d.category for d in service.require().documents.values()})
        if category not in known:
            raise QueryError(f"Unknown category '{category}'. Use one of: {', '.join(known)}.")
    if year_from is not None and year_to is not None and year_from > year_to:
        raise QueryError("year_from must not be after year_to.")
    return Filters(category, year_from, year_to)


Q = Query("", description="the search query", max_length=MAX_QUERY_LENGTH * 2)
CATEGORY = Query(None, description="science, literature, history or courses; empty = all")
YEAR_FROM = Query(None, ge=0, le=9999, description="earliest year of the library entry")
YEAR_TO = Query(None, ge=0, le=9999, description="latest year of the library entry")


# ------------------------------------------------------------------- endpoints
@router.get("/health", response_model=HealthOut, summary="Engine status")
def health(service: EngineService = Depends(get_service)) -> HealthOut:
    s = service.settings
    qdrant = (f"server at {s.qdrant_url}" if is_remote(s)
              else f"embedded, on disk at {s.qdrant_path}" if s.qdrant_path else "embedded, in memory")
    return HealthOut(
        status=service.status, detail=service.detail, version=__version__,
        documents=len(service.engine.documents) if service.engine else 0,
        build_seconds=round(service.build_seconds, 1) if service.build_seconds else None,
        engine=EngineInfo(model=s.model_name, qdrant=qdrant, bm25_k1=s.bm25_k1, bm25_b=s.bm25_b,
                          rrf_k=s.rrf_k, semantic_threshold=s.semantic_threshold),
    )


@router.get("/search", response_model=SearchOut, responses=ERRORS, summary="Search the library")
def search(
    q: str = Q,
    mode: Mode = Query("hybrid", description="hybrid (default), bm25 or semantic"),
    category: str | None = CATEGORY,
    year_from: int | None = YEAR_FROM,
    year_to: int | None = YEAR_TO,
    page: int = Query(1, ge=1, description="page number, from 1"),
    page_size: int = Query(10, ge=1, le=MAX_PAGE_SIZE),
    service: EngineService = Depends(get_service),
) -> SearchOut:
    filters = search_filters(service, category, year_from, year_to)
    started = time.perf_counter()
    response = service.run(lambda e: e.search(q, mode, filters, (page - 1) * page_size, page_size))
    return search_out(response, page, (time.perf_counter() - started) * 1000)


@router.get("/compare", response_model=CompareOut, responses=ERRORS,
            summary="The same query in all three modes")
def compare(
    q: str = Q,
    category: str | None = CATEGORY,
    year_from: int | None = YEAR_FROM,
    year_to: int | None = YEAR_TO,
    limit: int = Query(5, ge=1, le=15, description="results per mode"),
    service: EngineService = Depends(get_service),
) -> CompareOut:
    filters = search_filters(service, category, year_from, year_to)

    def run_all(engine: SearchEngine) -> dict[str, SearchOut]:
        out = {}
        for mode in ("bm25", "semantic", "hybrid"):
            started = time.perf_counter()
            response = engine.search(q, mode, filters, 0, limit)
            out[mode] = search_out(response, 1, (time.perf_counter() - started) * 1000)
        return out

    results = service.run(run_all)
    return CompareOut(query=results["hybrid"].query, **results)


@router.get("/documents", response_model=list[DocumentSummaryOut], responses={503: {"model": ErrorOut}},
            summary="Every document in the library")
def documents(service: EngineService = Depends(get_service)) -> list[DocumentSummaryOut]:
    engine = service.require()
    return [summary_out(d) for d in sorted(engine.documents.values(), key=lambda d: d.id)]


@router.get("/documents/{doc_id}", response_model=DocumentOut,
            responses={404: {"model": ErrorOut}, **ERRORS}, summary="One document, highlighted")
def document(
    doc_id: int = Path(description="document id"),
    q: str = Query("", description="highlight this query in the text", max_length=MAX_QUERY_LENGTH * 2),
    service: EngineService = Depends(get_service),
) -> DocumentOut:
    if doc_id not in service.require().documents:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} does not exist.")
    doc, highlight = service.run(lambda e: e.document(doc_id, q))
    return document_out(doc, highlight)


@router.get("/facets", response_model=FacetsOut, responses={503: {"model": ErrorOut}},
            summary="Categories and year range for the filters")
def facets(service: EngineService = Depends(get_service)) -> FacetsOut:
    return facets_out(service.require().facets())


@router.get("/evaluation", response_model=EvaluationOut, responses={503: {"model": ErrorOut}},
            summary="Run the query test suite (cached after the first call)")
def evaluation(service: EngineService = Depends(get_service)) -> EvaluationOut:
    results, seconds = service.evaluation()
    return evaluation_out(results, service.settings, seconds)


# ------------------------------------------------------------------ errors
def _friendly_validation_message(error: RequestValidationError) -> str:
    parts = []
    for e in error.errors():
        name = str(e["loc"][-1]) if e.get("loc") else "request"
        parts.append(f"{name}: {e['msg']}")
    return "; ".join(parts) or "Invalid request."


def _install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(QueryError)
    async def query_error(_: Request, error: QueryError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": _friendly_validation_message(error)})

    @app.exception_handler(EngineUnavailable)
    async def engine_unavailable(_: Request, error: EngineUnavailable) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(error)}, headers={"Retry-After": "5"})


# ------------------------------------------------------------------ factory
def cors_origins_from_env() -> list[str]:
    raw = os.environ.get("CORS_ORIGINS")
    if raw is None:
        return list(DEFAULT_CORS_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app(
    engine: SearchEngine | None = None,
    *,
    settings: Settings | None = None,
    engine_factory: Callable[[], SearchEngine] | None = None,
    build_on_startup: bool = True,
    background: bool = True,
    cors_origins: list[str] | None = None,
    web_dist: FilePath | None | Literal["auto"] = "auto",
) -> FastAPI:
    """Create the app.

    ``engine``: serve an engine that is already built (tests). Otherwise the engine
    is built on startup by ``engine_factory`` (default: the real model and the
    Qdrant chosen by the environment), in a background thread unless
    ``background`` is False.

    ``web_dist``: the built web app to serve at ``/`` (``"auto"``: ``WEB_DIST`` or
    ``frontend/dist`` if it exists; ``None``: API only).
    """
    settings = settings or (engine.settings if engine is not None else Settings.from_env())
    service = EngineService(settings, engine_factory)
    if engine is not None:
        service.use(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if build_on_startup:
            service.start(background=background)
        yield

    app = FastAPI(
        title="Library Search API",
        version=__version__,
        description="Hybrid search (BM25 + typo fallback + all-MiniLM-L6-v2 + RRF in Qdrant) "
                    "over a small digital library.",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.service = service
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins if cors_origins is not None else cors_origins_from_env(),
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    _install_error_handlers(app)
    app.include_router(router)
    mount_web_app(app, web_dist_from_env() if web_dist == "auto" else web_dist)  # last: API routes win
    return app


def _log_to_console() -> None:
    """Show the engine's own messages (e.g. "ready in 9.8 s") next to uvicorn's, without other libraries' INFO noise."""
    logger = logging.getLogger("library_search")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)


_log_to_console()
app = create_app()
