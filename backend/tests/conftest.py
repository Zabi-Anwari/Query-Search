"""Shared fixtures.

``fake_engine`` uses a tiny deterministic bag-of-words embedder, so the search
mechanics (filters, paging, fusion, validation) are tested in milliseconds.
``real_engine`` loads all-MiniLM-L6-v2; tests that use it are marked ``model``.
"""

from __future__ import annotations

import hashlib
import math

import pytest
from qdrant_client import QdrantClient

from library_search.config import Settings
from library_search.data import load_documents, load_queries
from library_search.search import SearchEngine
from library_search.tokenizer import tokenize


class FakeEmbedder:
    """Hashes words into a 256-dimensional count vector and normalises it."""

    dim = 256

    def encode(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            v = [0.0] * self.dim
            for token in tokenize(text):
                v[int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            vectors.append([x / norm for x in v])
        return vectors


@pytest.fixture(scope="session")
def documents():
    return load_documents()


@pytest.fixture(scope="session")
def queries():
    return {q.id: q for q in load_queries()}


@pytest.fixture(scope="session")
def fake_engine(documents):
    # no dictionary: every out-of-library word is a typo candidate (pure Levenshtein behaviour)
    return SearchEngine(Settings(), embedder=FakeEmbedder(), client=QdrantClient(":memory:"),
                        dictionary=None).build(documents)


@pytest.fixture(scope="session")
def real_engine(documents):
    return SearchEngine(Settings(), client=QdrantClient(":memory:")).build(documents)
