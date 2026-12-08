import pytest
from qdrant_client import models
from qdrant_client.hybrid.fusion import reciprocal_rank_fusion

from library_search.rrf import rrf_contribution, rrf_fuse


def test_first_place_is_worth_one_over_k():
    assert rrf_contribution(0, k=60) == pytest.approx(1 / 60)
    assert rrf_contribution(1, k=60) == pytest.approx(1 / 61)


def test_documents_high_in_both_lists_win():
    fused = dict(rrf_fuse([["a", "b", "c"], ["b", "c", "d"]], k=60))
    assert fused["b"] == pytest.approx(1 / 61 + 1 / 60)
    assert fused["a"] == pytest.approx(1 / 60)
    assert max(fused, key=fused.get) == "b"


def test_weights_must_match_rankings():
    with pytest.raises(ValueError):
        rrf_fuse([["a"], ["b"]], weights=[1.0])


@pytest.mark.parametrize("k", [2, 60])
def test_same_scores_as_qdrant_fusion(k):
    lists = [[3, 1, 2, 7], [2, 3, 9]]
    responses = [[models.ScoredPoint(id=i, version=0, score=1.0) for i in ranking] for ranking in lists]
    qdrant = {p.id: p.score for p in reciprocal_rank_fusion(responses, limit=10, ranking_constant_k=k)}
    ours = dict(rrf_fuse(lists, k=k))
    assert ours.keys() == qdrant.keys()
    for doc_id, score in ours.items():
        assert score == pytest.approx(qdrant[doc_id])


def test_lecture_output_fits_k_equal_2():
    # The class notebook printed 0.70 and 0.50 with Qdrant's default k (= 2):
    # 1/2 + 1/5 = 0.70 (ranks 0 and 3) and 1/3 + 1/6 = 0.50 (ranks 1 and 4)
    assert rrf_contribution(0, 2) + rrf_contribution(3, 2) == pytest.approx(0.70)
    assert rrf_contribution(1, 2) + rrf_contribution(4, 2) == pytest.approx(0.50)
