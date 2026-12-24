"""Retrieval metrics: Recall@k, MRR@k and nDCG@k for one query."""
import math


def dedupe(ranked):
    """Keep each doc ID once, at its first position."""
    seen = set()
    out = []
    for doc in ranked:
        if doc not in seen:
            seen.add(doc)
            out.append(doc)
    return out


def recall_at_k(ranked, rels, k):
    """Share of the relevant docs found in the top k. None if nothing is relevant."""
    relevant = {d for d, grade in rels.items() if grade > 0}
    if not relevant:
        return None
    top = dedupe(ranked)[:k]
    return sum(1 for d in top if d in relevant) / len(relevant)


def mrr_at_k(ranked, rels, k):
    """1 / rank of the first relevant doc in the top k, 0 if none. None if nothing is relevant."""
    relevant = {d for d, grade in rels.items() if grade > 0}
    if not relevant:
        return None
    for rank, doc in enumerate(dedupe(ranked)[:k], start=1):
        if doc in relevant:
            return 1 / rank
    return 0.0


def ndcg_at_k(ranked, rels, k):
    """Graded relevance, discounted by position, scaled so a perfect order scores 1."""
    gains = {d: grade for d, grade in rels.items() if grade > 0}
    if not gains:
        return None
    dcg = sum(gains.get(d, 0) / math.log2(i + 2) for i, d in enumerate(dedupe(ranked)[:k]))
    ideal = sorted(gains.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg
