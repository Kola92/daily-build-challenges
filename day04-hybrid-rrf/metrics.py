"""Scoring a ranked list against the right answers."""


def recall_at_k(ranked, relevant, k=5):
    """Share of the right chunks that made the top k. 1.0 = all of them."""
    if not relevant:
        return 0.0
    return len(set(ranked[:k]) & set(relevant)) / len(relevant)


def reciprocal_rank(ranked, relevant, k=10):
    """1 / position of the first right chunk in the top k, or 0 if none is there.
    1st = 1.0, 2nd = 0.5, 3rd = 0.33. Averaged over questions, this is MRR."""
    for pos, doc in enumerate(ranked[:k], start=1):
        if doc in relevant:
            return 1 / pos
    return 0.0
