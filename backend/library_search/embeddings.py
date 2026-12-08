"""Text embeddings. The real model is loaded lazily, on first use."""

from __future__ import annotations

import os
from typing import Protocol

# Hugging Face prints a symlink warning on every Windows start; the cache works without symlinks.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


class Embedder(Protocol):
    def encode(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerEmbedder:
    """all-MiniLM-L6-v2 (384 dimensions), unit-length vectors, so cosine = dot product."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model = None

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # heavy import, done once

            # Use the downloaded copy without asking the Hub first: faster start-up,
            # and it works offline. Download only the first time.
            try:
                self._model = SentenceTransformer(self.model_name, local_files_only=True)
            except Exception:
                self._model = SentenceTransformer(self.model_name)
        return self._model

    def encode(self, texts: list[str]) -> list[list[float]]:
        vectors = self._load().encode(texts, normalize_embeddings=True, convert_to_numpy=True,
                                      show_progress_bar=False)
        return vectors.tolist()
