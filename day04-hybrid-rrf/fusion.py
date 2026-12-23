"""Reciprocal Rank Fusion: merge ranked lists using only each document's position."""
from collections import defaultdict


def rrf_scores(rankings, k=60, weights=None):
    """Score every document that appears in any list.

    rankings: a list of ranked lists, each a list of doc ids, best first.
    A document gets weight / (k + rank) from every list it appears in, added up.
    weights: one number per list (None = all 1.0, plain RRF). A weight of 2 means
    that retriever's opinion counts double; 0 means it's ignored.
    It also returns each document's best (lowest) rank, used to break ties.
    """
    if weights is None:
        weights = [1.0] * len(rankings)
    if len(weights) != len(rankings):
        raise ValueError(f"{len(rankings)} rankings but {len(weights)} weights")
    scores = defaultdict(float)
    best_rank = {}
    for ranked, weight in zip(rankings, weights):
        for rank, doc_id in enumerate(ranked, start=1):
            scores[doc_id] += weight / (k + rank)
            best_rank[doc_id] = min(best_rank.get(doc_id, rank), rank)
    return dict(scores), best_rank


def rrf(rankings, k=60, top_n=10, weights=None):
    """Fused list of doc ids, best first. top_n=None returns all of them."""
    scores, best_rank = rrf_scores(rankings, k, weights)
    # Highest score first. Ties: the doc with the better single rank wins, then
    # the doc id, so the same input always gives the same order. round() stops
    # floating-point noise (0.1 + 0.2 != 0.3) from deciding a tie.
    order = sorted(scores, key=lambda d: (-round(scores[d], 12), best_rank[d], d))
    return order if top_n is None else order[:top_n]
