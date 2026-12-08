"""Qdrant: client creation and the collection with dense + sparse vectors."""

from __future__ import annotations

from qdrant_client import QdrantClient, models

from .bm25 import SparseWeights
from .config import Settings
from .data import Document

DENSE = "dense"
SPARSE = "sparse"


def make_client(settings: Settings) -> QdrantClient:
    """Server/Cloud if QDRANT_URL is set, embedded on disk if QDRANT_PATH is set, else in memory."""
    if settings.qdrant_url:
        return QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
    if settings.qdrant_path:
        return QdrantClient(path=settings.qdrant_path)
    return QdrantClient(":memory:")


def is_remote(settings: Settings) -> bool:
    return bool(settings.qdrant_url)


def to_sparse(weights: SparseWeights) -> models.SparseVector:
    return models.SparseVector(indices=weights.indices, values=weights.values)


def build_collection(
    client: QdrantClient,
    settings: Settings,
    documents: list[Document],
    dense_vectors: list[list[float]],
    sparse_vectors: list[SparseWeights],
) -> None:
    """(Re)create the collection and upload every document as one point."""
    name = settings.collection
    if client.collection_exists(name):
        client.delete_collection(name)
    client.create_collection(
        collection_name=name,
        vectors_config={DENSE: models.VectorParams(size=len(dense_vectors[0]), distance=models.Distance.COSINE)},
        sparse_vectors_config={SPARSE: models.SparseVectorParams()},
    )
    if is_remote(settings):
        # Filters work without indexes too; on a server they make filtering fast.
        client.create_payload_index(name, "category", field_schema=models.PayloadSchemaType.KEYWORD)
        client.create_payload_index(name, "year", field_schema=models.PayloadSchemaType.INTEGER)

    client.upsert(
        collection_name=name,
        points=[
            models.PointStruct(id=doc.id, vector={DENSE: dense, SPARSE: to_sparse(sparse)}, payload=doc.payload)
            for doc, dense, sparse in zip(documents, dense_vectors, sparse_vectors)
        ],
        wait=True,
    )
