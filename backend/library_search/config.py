"""Engine settings, read from environment variables with sensible defaults.

Qdrant connection, in order of priority:
  * ``QDRANT_URL`` (+ optional ``QDRANT_API_KEY``) -> a Qdrant server or Qdrant Cloud;
  * ``QDRANT_PATH``                                -> embedded Qdrant saved to a folder;
  * neither                                        -> embedded Qdrant in memory (default).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return float(value) if value else default


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value else default


@dataclass(frozen=True)
class Settings:
    data_dir: Path = DEFAULT_DATA_DIR

    # Qdrant
    qdrant_url: str | None = None
    qdrant_api_key: str | None = None
    qdrant_path: str | None = None
    collection: str = "library"

    # Embeddings
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    # BM25
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    title_weight: int = 2          # title tokens are counted this many times

    # Query correction
    min_prefix_length: int = 5     # shortest query word that may be expanded as a prefix
    max_prefix_expansions: int = 3
    typo_prefix_length: int = 1    # a typo fix must keep this many first letters
    use_dictionary: bool = True    # never "correct" real English words (see dictionary.py)

    # Hybrid search
    rrf_k: int = 60
    prefetch_limit: int = 50       # candidates taken from each side before fusion

    # Relevance: minimum cosine similarity for a dense result to count as a match.
    # Measured with scripts/dense_scores.py: queries that should find nothing reach
    # at most 0.157 ("chocolate cake recipe"); the paraphrase that only semantic
    # search can find scores 0.306 ("a man who wakes up as a bug"). 0.23 is the midpoint.
    semantic_threshold: float = 0.23

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            data_dir=Path(os.getenv("LIBRARY_DATA_DIR", str(DEFAULT_DATA_DIR))),
            qdrant_url=os.getenv("QDRANT_URL") or None,
            qdrant_api_key=os.getenv("QDRANT_API_KEY") or None,
            qdrant_path=os.getenv("QDRANT_PATH") or None,
            collection=os.getenv("QDRANT_COLLECTION", "library"),
            model_name=os.getenv("EMBEDDING_MODEL", cls.model_name),
            bm25_k1=_env_float("BM25_K1", cls.bm25_k1),
            bm25_b=_env_float("BM25_B", cls.bm25_b),
            rrf_k=_env_int("RRF_K", cls.rrf_k),
            semantic_threshold=_env_float("SEMANTIC_THRESHOLD", cls.semantic_threshold),
        )
