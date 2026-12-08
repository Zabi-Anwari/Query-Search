"""Owns the search engine for the lifetime of the API process.

Building the engine (loading the model, embedding the documents, filling Qdrant)
takes several seconds, so it runs in a background thread. Until it finishes, the
health endpoint reports ``starting`` and search endpoints answer 503 with a
friendly message, so the web app can show "loading" instead of failing. If the
build fails (for example, ``QDRANT_URL`` points at a server that is down), the
status becomes ``error`` and the message says what to fix. A Qdrant server gets a
few more tries first, because it may still be starting (``docker compose up``).

Searches are run one at a time under a lock. Embedded Qdrant and the model are
not documented as thread-safe, and a search takes only milliseconds.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Literal, TypeVar

from library_search.config import Settings
from library_search.data import load_queries
from library_search.evaluation import QueryResult, evaluate
from library_search.search import SearchEngine

log = logging.getLogger("library_search.api")

Status = Literal["starting", "ready", "error"]
T = TypeVar("T")

LOADING_MESSAGE = "The search index is still loading. Try again in a few seconds."
REMOTE_ATTEMPTS = 6          # tries to reach a Qdrant server before reporting an error
RETRY_SECONDS = 5.0


class EngineUnavailable(RuntimeError):
    """The engine is still being built, or building it failed."""


class EngineService:
    def __init__(self, settings: Settings, factory: Callable[[], SearchEngine] | None = None,
                 *, retry_seconds: float | None = None) -> None:
        self.settings = settings
        self.retry_seconds = RETRY_SECONDS if retry_seconds is None else retry_seconds
        self._factory = factory or (lambda: SearchEngine(settings).build())
        self.status: Status = "starting"
        self.detail: str | None = LOADING_MESSAGE
        self.engine: SearchEngine | None = None
        self.build_seconds: float | None = None
        self._lock = threading.Lock()
        self._evaluation: tuple[list[QueryResult], float] | None = None

    # ------------------------------------------------------------------ lifecycle
    def use(self, engine: SearchEngine) -> None:
        """Serve an engine that is already built (tests, notebooks)."""
        self.engine, self.status, self.detail = engine, "ready", None

    def start(self, background: bool = True) -> None:
        if self.status != "starting" or self.engine is not None:
            return
        if background:
            threading.Thread(target=self._build, name="engine-build", daemon=True).start()
        else:
            self._build()

    def _build(self) -> None:
        started = time.perf_counter()
        attempts = REMOTE_ATTEMPTS if self.settings.qdrant_url else 1
        for attempt in range(1, attempts + 1):
            try:
                engine = self._factory()
                break
            except Exception as error:  # report any failure through /api/health
                if attempt < attempts:
                    log.warning("Building the search engine failed (%s: %s); try %d of %d, next in %.0f s",
                                type(error).__name__, error, attempt, attempts, self.retry_seconds)
                    time.sleep(self.retry_seconds)
                    continue
                log.exception("Building the search engine failed")
                self.status, self.detail = "error", self._explain(error)
                return
        self.build_seconds = time.perf_counter() - started
        self.engine, self.status, self.detail = engine, "ready", None
        log.info("Search engine ready in %.1f s (%d documents)", self.build_seconds, len(engine.documents))

    def _explain(self, error: Exception) -> str:
        if self.settings.qdrant_url:
            return (f"Could not reach the Qdrant server at {self.settings.qdrant_url} "
                    f"({type(error).__name__}: {error}). Start the server, fix QDRANT_URL, "
                    "or unset it to use embedded Qdrant.")
        return f"The search index could not be built ({type(error).__name__}: {error})."

    # -------------------------------------------------------------------- access
    def require(self) -> SearchEngine:
        if self.status != "ready" or self.engine is None:
            raise EngineUnavailable(self.detail or LOADING_MESSAGE)
        return self.engine

    def run(self, task: Callable[[SearchEngine], T]) -> T:
        engine = self.require()
        with self._lock:
            return task(engine)

    def evaluation(self) -> tuple[list[QueryResult], float]:
        """Results of the query test suite and the seconds it took (computed once, then cached)."""
        engine = self.require()
        with self._lock:
            if self._evaluation is None:
                started = time.perf_counter()
                results = evaluate(engine, load_queries(self.settings.data_dir))
                self._evaluation = (results, time.perf_counter() - started)
            return self._evaluation
