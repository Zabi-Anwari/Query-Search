"""Reciprocal Rank Fusion, written by hand to check Qdrant's fused scores.

    RRF(d) = Σ over ranked lists L containing d of  1 / (k + rank_L(d))

Convention: like Qdrant, ranks are counted **from 0**, so first place is worth
exactly 1/k (with k = 60: 1/60 ≈ 0.0167). Many texts count ranks from 1, which
gives 1/61 for first place; the ranking is the same, only the numbers shift.
With weights, Qdrant uses 1 / ((rank + 1) / w + k − 1), which reduces to the
formula above when w = 1.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence


def rrf_contribution(rank0: int, k: int = 60, weight: float = 1.0) -> float:
    if weight <= 0:
        return 0.0
    return 1.0 / ((rank0 + 1.0) / weight + k - 1.0)


def rrf_fuse(
    rankings: Sequence[Sequence[Hashable]],
    k: int = 60,
    weights: Sequence[float] | None = None,
) -> list[tuple[Hashable, float]]:
    """Fuse ranked id lists; returns (id, score) best first.

    Ties keep first-seen order (lists in the order given), as Qdrant does.
    """
    if weights is not None and len(weights) != len(rankings):
        raise ValueError("need one weight per ranking")
    scores: dict[Hashable, float] = {}
    for list_index, ranking in enumerate(rankings):
        weight = weights[list_index] if weights is not None else 1.0
        for rank0, item in enumerate(ranking):
            scores[item] = scores.get(item, 0.0) + rrf_contribution(rank0, k, weight)
    return sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
