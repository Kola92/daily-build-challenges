"""Reciprocal Rank Fusion: merge ranked lists using only each document's position."""
from collections import defaultdict


def rrf_scores(rankings, k=60):
    """Score every document that appears in any list.

    rankings: a list of ranked lists, each a list of doc ids, best first.
    A document gets 1 / (k + rank) from every list it appears in, added up.
    It also returns each document's best (lowest) rank, used to break ties.
    """
    scores = defaultdict(float)
    best_rank = {}
    for ranked in rankings:
        for rank, doc_id in enumerate(ranked, start=1):
            scores[doc_id] += 1 / (k + rank)
            best_rank[doc_id] = min(best_rank.get(doc_id, rank), rank)
    return dict(scores), best_rank


def rrf(rankings, k=60, top_n=10):
    """Fused list of doc ids, best first. top_n=None returns all of them."""
    scores, best_rank = rrf_scores(rankings, k)
    # Highest score first. Ties: the doc with the better single rank wins, then
    # the doc id, so the same input always gives the same order. round() stops
    # floating-point noise (0.1 + 0.2 != 0.3) from deciding a tie.
    order = sorted(scores, key=lambda d: (-round(scores[d], 12), best_rank[d], d))
    return order if top_n is None else order[:top_n]
