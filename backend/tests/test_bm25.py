import math

import pytest
from rank_bm25 import BM25Okapi

from library_search.bm25 import BM25Index
from library_search.tokenizer import content_tokens, tokenize


def test_score_matches_hand_calculation():
    # N=2, df(c)=1 -> IDF = ln(1 + 1.5/1.5) = ln 2
    # doc 2: |d|=3, avgdl=2.5, f=2 -> 2·2.5 / (2 + 1.5·(0.25 + 0.75·3/2.5)) = 5 / 3.725
    index = BM25Index({1: ["a", "b"], 2: ["b", "c", "c"]}, k1=1.5, b=0.75)
    assert index.score(["c"], 2) == pytest.approx(math.log(2) * 5 / 3.725)
    assert index.score(["c"], 1) == 0.0


def test_idf_is_always_positive_even_for_words_in_every_document():
    index = BM25Index({1: ["the", "cat"], 2: ["the", "dog"]})
    assert index.idf["the"] > 0
    assert index.idf["cat"] > index.idf["the"]


def test_term_frequency_saturates():
    index = BM25Index({1: ["x"] + ["pad"] * 9, 2: ["x"] * 2 + ["pad"] * 8, 3: ["x"] * 8 + ["pad"] * 2, 4: ["y"] * 10})
    one, two, eight = (index.score(["x"], d) for d in (1, 2, 3))
    assert one < two < eight
    assert eight < 8 * one          # 8 mentions are worth far less than 8× one mention
    assert eight < index.idf["x"] * (index.k1 + 1)   # the TF part never exceeds k1 + 1


def test_long_documents_are_penalised():
    index = BM25Index({1: ["x", "a"], 2: ["x"] + ["b"] * 20, 3: ["c"] * 5})
    assert index.score(["x"], 1) > index.score(["x"], 2)


def test_sparse_dot_product_equals_score():
    index = BM25Index({1: ["a", "b", "b"], 2: ["b", "c"], 3: ["c", "d", "a"]})
    query = ["a", "b", "zzz"]
    q = dict(zip(index.query_vector(query).indices, index.query_vector(query).values))
    for doc_id in (1, 2, 3):
        d = dict(zip(index.doc_vector(doc_id).indices, index.doc_vector(doc_id).values))
        dot = sum(q[i] * d[i] for i in q if i in d)
        assert dot == pytest.approx(index.score(query, doc_id))


def test_unknown_or_empty_query_gives_empty_vector():
    index = BM25Index({1: ["a"]})
    assert not index.query_vector(["nothing"])
    assert not index.query_vector([])
    assert index.search(["nothing"]) == []


def test_search_respects_allowed_ids():
    index = BM25Index({1: ["a"], 2: ["a", "b"], 3: ["b"]})
    assert [d for d, _ in index.search(["a"], allowed={2, 3})] == [2]


@pytest.mark.parametrize("query, expected", [
    ("NLP-305", 14), ("1453", 12), ("CRISPR-Cas9", 2), ("Shams of Tabriz", 6), ("python", 4),
])
def test_top_result_agrees_with_rank_bm25(documents, query, expected):
    tokens = {d.id: tokenize(d.title) * 2 + tokenize(d.text) for d in documents}
    ours = BM25Index(tokens).search(content_tokens(query))
    reference = BM25Okapi(list(tokens.values())).get_scores(content_tokens(query))
    ref_top = list(tokens)[max(range(len(reference)), key=lambda i: reference[i])]
    assert ours[0][0] == ref_top
    if query != "python":   # python is in two documents; only check agreement there
        assert ours[0][0] == expected
