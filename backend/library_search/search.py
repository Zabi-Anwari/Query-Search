"""The search engine: BM25, semantic and hybrid search over one Qdrant collection.

Modes
  * ``bm25``     – BM25 (Qdrant sparse vectors) on the corrected query words
                   (prefix expansion + Levenshtein typo fallback).
  * ``semantic`` – the query embedded exactly as typed: a pure dense baseline.
  * ``hybrid``   – BM25 on the corrected words + dense search on the corrected text,
                   fused by Qdrant with Reciprocal Rank Fusion (k = 60).

Every mode supports category/year filters and offset/limit pagination, done by
Qdrant. A dense result counts only if its cosine similarity reaches
``semantic_threshold``; BM25 returns only documents that share a word with the
query. If nothing passes, the response says "no good match" instead of returning
unrelated documents.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from qdrant_client import QdrantClient, models

from .bm25 import BM25Index
from .config import Settings
from .data import Document, load_documents
from .dictionary import model_dictionary
from .embeddings import Embedder, SentenceTransformerEmbedder
from .fuzzy import QueryCorrection, QueryCorrector
from .highlight import Highlight, highlight_document
from .rrf import rrf_fuse
from .store import DENSE, SPARSE, build_collection, make_client, to_sparse
from .tokenizer import STOPWORDS, tokenize

MODES = ("hybrid", "bm25", "semantic")
MAX_QUERY_LENGTH = 300
MAX_PAGE_SIZE = 50
_DEFAULT = object()


class QueryError(ValueError):
    """The request cannot be searched (empty query, bad mode, bad paging…)."""


@dataclass(frozen=True)
class Filters:
    category: str | None = None
    year_from: int | None = None
    year_to: int | None = None

    @classmethod
    def from_dict(cls, data: dict | None) -> "Filters":
        data = data or {}
        return cls(data.get("category"), data.get("year_from"), data.get("year_to"))

    @property
    def active(self) -> bool:
        return any(v is not None for v in (self.category, self.year_from, self.year_to))

    def allows(self, doc: Document) -> bool:
        if self.category is not None and doc.category != self.category:
            return False
        if self.year_from is not None and doc.year < self.year_from:
            return False
        if self.year_to is not None and doc.year > self.year_to:
            return False
        return True

    def to_qdrant(self) -> models.Filter | None:
        must: list[models.Condition] = []
        if self.category is not None:
            must.append(models.FieldCondition(key="category", match=models.MatchValue(value=self.category)))
        if self.year_from is not None or self.year_to is not None:
            must.append(models.FieldCondition(key="year", range=models.Range(gte=self.year_from, lte=self.year_to)))
        return models.Filter(must=must) if must else None


@dataclass(frozen=True)
class Hit:
    document: Document
    score: float
    rank: int                       # position in the whole result list, from 1
    highlight: Highlight
    explain: dict = field(default_factory=dict)  # per-method ranks/scores (hybrid)


@dataclass(frozen=True)
class SearchResponse:
    query: str
    mode: str
    filters: Filters
    hits: list[Hit]
    total: int
    offset: int
    limit: int
    correction: QueryCorrection
    message: str | None = None

    @property
    def has_next(self) -> bool:
        return self.offset + len(self.hits) < self.total

    @property
    def no_good_match(self) -> bool:
        return self.total == 0


class SearchEngine:
    def __init__(
        self,
        settings: Settings | None = None,
        embedder: Embedder | None = None,
        client: QdrantClient | None = None,
        dictionary: frozenset[str] | None | object = _DEFAULT,
    ) -> None:
        """``dictionary``: correctly spelled words the typo fallback must not touch.
        Default: the embedding model's vocabulary (if ``settings.use_dictionary``)."""
        self.settings = settings or Settings.from_env()
        self.embedder = embedder or SentenceTransformerEmbedder(self.settings.model_name)
        self.client = client or make_client(self.settings)
        self._dictionary = dictionary
        self.documents: dict[int, Document] = {}
        self.bm25: BM25Index | None = None
        self.corrector: QueryCorrector | None = None

    # ------------------------------------------------------------------ indexing
    def index_tokens(self, doc: Document) -> list[str]:
        """Tokens BM25 indexes: the title counts ``title_weight`` times."""
        return tokenize(doc.title) * self.settings.title_weight + tokenize(doc.text)

    @staticmethod
    def embedding_text(doc: Document) -> str:
        return f"{doc.title}. {doc.text}"

    def build(self, documents: list[Document] | None = None) -> "SearchEngine":
        docs = documents if documents is not None else load_documents(self.settings.data_dir)
        self.documents = {doc.id: doc for doc in docs}
        self.bm25 = BM25Index({d.id: self.index_tokens(d) for d in docs},
                              k1=self.settings.bm25_k1, b=self.settings.bm25_b)
        if self._dictionary is _DEFAULT:
            self._dictionary = model_dictionary(self.settings.model_name) if self.settings.use_dictionary else None
        self.corrector = QueryCorrector(self.bm25.df, self.settings.min_prefix_length,
                                        self.settings.max_prefix_expansions,
                                        self.settings.typo_prefix_length, self._dictionary)
        dense = self.embedder.encode([self.embedding_text(d) for d in docs])
        sparse = [self.bm25.doc_vector(d.id) for d in docs]
        build_collection(self.client, self.settings, docs, dense, sparse)
        return self

    @property
    def ready(self) -> bool:
        return self.bm25 is not None

    def facets(self) -> dict:
        categories: dict[str, int] = {}
        for doc in self.documents.values():
            categories[doc.category] = categories.get(doc.category, 0) + 1
        years = [d.year for d in self.documents.values()]
        return {"categories": dict(sorted(categories.items())),
                "year_min": min(years), "year_max": max(years), "documents": len(years)}

    # ------------------------------------------------------------------- search
    def search(
        self,
        query: str,
        mode: str = "hybrid",
        filters: Filters | dict | None = None,
        offset: int = 0,
        limit: int = 10,
        min_score: float | None | object = _DEFAULT,
    ) -> SearchResponse:
        """Search the library.

        ``min_score`` overrides the dense relevance threshold; ``None`` disables it
        (the evaluation uses that to show raw semantic rankings).
        """
        if not self.ready:
            raise RuntimeError("call build() before search()")
        query = self._validate(query, mode, offset, limit)
        filters = filters if isinstance(filters, Filters) else Filters.from_dict(filters)
        threshold = self.settings.semantic_threshold if min_score is _DEFAULT else min_score
        correction = self.corrector.correct(query)

        if mode == "bm25":
            ranked, total, explain = self._bm25(correction, filters, offset, limit)
        elif mode == "semantic":
            ranked, total, explain = self._semantic(query, filters, offset, limit, threshold)
        else:
            ranked, total, explain = self._hybrid(query, correction, filters, offset, limit, threshold)

        patterns = highlight_patterns(correction)
        hits = [
            Hit(document=self.documents[doc_id], score=score, rank=offset + i + 1,
                highlight=highlight_document(self.documents[doc_id].title, self.documents[doc_id].text, patterns),
                explain=explain.get(doc_id, {}))
            for i, (doc_id, score) in enumerate(ranked)
        ]
        message = None
        if total == 0:
            message = self._no_match_message(query, mode, correction, filters)
        elif offset >= total:
            message = "This page is past the last result."
        return SearchResponse(query, mode, filters, hits, total, offset, limit, correction, message)

    @staticmethod
    def _no_match_message(query: str, mode: str, correction: QueryCorrection, filters: Filters) -> str:
        """Say why nothing was found, so the next query can do better."""
        if filters.active:
            return f"No good match for “{query}” with these filters. Try removing some filters."
        if mode != "semantic" and not correction.search_terms:
            reason = ("has only very common words, which keyword search skips" if correction.words
                      else "has no words to search for")
            return f"“{query}” {reason}. Add a word that says what you are looking for."
        if mode == "bm25":
            return f"None of the words in “{query}” appear in the library."
        if mode == "semantic":
            return f"Nothing in the library is close enough in meaning to “{query}”."
        return f"No text contains the words in “{query}”, and none is close enough in meaning."

    def compare(self, query: str, filters: Filters | dict | None = None, limit: int = 3,
                min_score: float | None | object = _DEFAULT) -> dict[str, SearchResponse]:
        """The same query in all three modes (for the evaluation and the Compare page)."""
        return {mode: self.search(query, mode, filters, 0, limit, min_score) for mode in ("bm25", "semantic", "hybrid")}

    def document(self, doc_id: int, query: str | None = None) -> tuple[Document, Highlight | None]:
        doc = self.documents[doc_id]
        if not query or not query.strip():
            return doc, None
        patterns = highlight_patterns(self.corrector.correct(query))
        return doc, highlight_document(doc.title, doc.text, patterns)

    # ------------------------------------------------------------ the three modes
    def _bm25(self, correction: QueryCorrection, filters: Filters, offset: int, limit: int):
        terms = list(correction.search_terms)
        vector = self.bm25.query_vector(terms)
        if not vector:
            return [], 0, {}
        allowed = {i for i, d in self.documents.items() if filters.allows(d)}
        total = len(self.bm25.search(terms, allowed))
        points = self.client.query_points(
            self.settings.collection, query=to_sparse(vector), using=SPARSE,
            query_filter=filters.to_qdrant(), offset=offset, limit=limit, with_payload=False,
        ).points
        ranked = [(int(p.id), float(p.score)) for p in points]
        return ranked, total, {doc_id: {"bm25_score": s} for doc_id, s in ranked}

    def _dense_candidates(self, vector: list[float], filters: Filters, limit: int, threshold) -> list[tuple[int, float]]:
        points = self.client.query_points(
            self.settings.collection, query=vector, using=DENSE, query_filter=filters.to_qdrant(),
            limit=limit, score_threshold=threshold, with_payload=False,
        ).points
        return [(int(p.id), float(p.score)) for p in points]

    def _sparse_candidates(self, correction: QueryCorrection, filters: Filters, limit: int) -> list[tuple[int, float]]:
        vector = self.bm25.query_vector(list(correction.search_terms))
        if not vector:
            return []
        points = self.client.query_points(
            self.settings.collection, query=to_sparse(vector), using=SPARSE,
            query_filter=filters.to_qdrant(), limit=limit, with_payload=False,
        ).points
        return [(int(p.id), float(p.score)) for p in points]

    def _semantic(self, query: str, filters: Filters, offset: int, limit: int, threshold):
        vector = self.embedder.encode([query])[0]
        candidates = self._dense_candidates(vector, filters, len(self.documents), threshold)
        points = self.client.query_points(
            self.settings.collection, query=vector, using=DENSE, query_filter=filters.to_qdrant(),
            offset=offset, limit=limit, score_threshold=threshold, with_payload=False,
        ).points
        ranked = [(int(p.id), float(p.score)) for p in points]
        return ranked, len(candidates), {doc_id: {"semantic_score": s} for doc_id, s in ranked}

    def _hybrid(self, query: str, correction: QueryCorrection, filters: Filters, offset: int, limit: int, threshold):
        dense_text = correction.corrected_text if correction.typo_fixes else query
        dense_vector = self.embedder.encode([dense_text])[0]
        sparse_vector = self.bm25.query_vector(list(correction.search_terms))
        depth = max(self.settings.prefetch_limit, offset + limit)
        qfilter = filters.to_qdrant()

        prefetch = []
        if sparse_vector:
            prefetch.append(models.Prefetch(query=to_sparse(sparse_vector), using=SPARSE,
                                            filter=qfilter, limit=depth))
        prefetch.append(models.Prefetch(query=dense_vector, using=DENSE, filter=qfilter,
                                        limit=depth, score_threshold=threshold))
        points = self.client.query_points(
            self.settings.collection, prefetch=prefetch,
            query=models.RrfQuery(rrf=models.Rrf(k=self.settings.rrf_k)),
            query_filter=qfilter, offset=offset, limit=limit, with_payload=False,
        ).points
        ranked = [(int(p.id), float(p.score)) for p in points]

        # The same two candidate lists, fetched on their own: they give the total
        # and explain each fused score (rank in each list, and our own RRF value).
        sparse_list = self._sparse_candidates(correction, filters, depth)
        dense_list = self._dense_candidates(dense_vector, filters, depth, threshold)
        lists = [[i for i, _ in sparse_list], [i for i, _ in dense_list]] if sparse_vector else [[i for i, _ in dense_list]]
        manual = dict(rrf_fuse(lists, k=self.settings.rrf_k))
        sparse_rank = {doc_id: r for r, (doc_id, _) in enumerate(sparse_list, start=1)}
        dense_rank = {doc_id: r for r, (doc_id, _) in enumerate(dense_list, start=1)}
        sparse_score, dense_score = dict(sparse_list), dict(dense_list)
        explain = {
            doc_id: {
                "bm25_rank": sparse_rank.get(doc_id), "bm25_score": sparse_score.get(doc_id),
                "semantic_rank": dense_rank.get(doc_id), "semantic_score": dense_score.get(doc_id),
                "rrf_manual": manual.get(doc_id),
            }
            for doc_id in {i for i, _ in ranked}
        }
        total = len(set(sparse_rank) | set(dense_rank))
        return ranked, total, explain

    # ------------------------------------------------------------------- helpers
    @staticmethod
    def _validate(query, mode: str, offset: int, limit: int) -> str:
        if not isinstance(query, str) or not query.strip():
            raise QueryError("Please type something to search for.")
        query = " ".join(query.split())
        if len(query) > MAX_QUERY_LENGTH:
            raise QueryError(f"The query is too long (maximum {MAX_QUERY_LENGTH} characters).")
        if mode not in MODES:
            raise QueryError(f"Unknown mode '{mode}'. Use one of: {', '.join(MODES)}.")
        if offset < 0:
            raise QueryError("offset must be 0 or more.")
        if not 1 <= limit <= MAX_PAGE_SIZE:
            raise QueryError(f"limit must be between 1 and {MAX_PAGE_SIZE}.")
        return query


def highlight_patterns(correction: QueryCorrection) -> list[str]:
    """What to highlight: the whole phrase, each meaningful query word, and every
    word the correction searched for (typo fixes and prefix expansions).
    Longest first, so a phrase wins over its single words."""
    words = [w for w in tokenize(correction.original) if w not in STOPWORDS and len(w) >= 2]
    patterns = []
    if len(words) > 1:
        patterns.append(correction.original)
    patterns.extend(words)
    for fix in correction.words:
        if fix.kind in ("typo", "prefix"):
            patterns.extend(fix.replacements)
    unique = list(dict.fromkeys(p for p in patterns if p))
    return sorted(unique, key=len, reverse=True)
