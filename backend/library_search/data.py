"""Loading the library documents and the query test matrix."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .config import DEFAULT_DATA_DIR

CATEGORIES = ("science", "literature", "history", "courses")


@dataclass(frozen=True)
class Document:
    id: int
    title: str
    category: str
    year: int
    text: str

    @property
    def payload(self) -> dict:
        return {"id": self.id, "title": self.title, "category": self.category,
                "year": self.year, "text": self.text}


@dataclass(frozen=True)
class TestQuery:
    __test__ = False  # not a pytest test class, despite the name

    id: str
    group: str
    query: str
    expected: tuple[int, ...]
    expect: str
    predicted_winner: str
    purpose: str
    in_report: bool
    filters: dict = field(default_factory=dict)
    typos: tuple[dict, ...] = ()
    highlight: tuple[str, ...] = ()
    page_size: int | None = None
    pages: int | None = None
    same_as_query: str | None = None


def load_documents(data_dir: Path = DEFAULT_DATA_DIR) -> list[Document]:
    raw = json.loads((Path(data_dir) / "documents.json").read_text(encoding="utf-8"))
    return [Document(**item) for item in raw]


def load_queries(data_dir: Path = DEFAULT_DATA_DIR) -> list[TestQuery]:
    raw = json.loads((Path(data_dir) / "queries.json").read_text(encoding="utf-8"))
    queries = []
    for item in raw["queries"]:
        item = dict(item)
        item["expected"] = tuple(item["expected"])
        item["typos"] = tuple(item.get("typos", ()))
        item["highlight"] = tuple(item.get("highlight", ()))
        queries.append(TestQuery(**item))
    return queries
