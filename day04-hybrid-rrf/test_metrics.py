import pytest

from metrics import recall_at_k, reciprocal_rank


def test_recall_counts_how_many_right_chunks_made_the_cut():
    assert recall_at_k(["a", "b", "c"], {"a"}, k=5) == 1.0
    assert recall_at_k(["a", "x", "y", "z", "w", "b"], {"a", "b"}, k=5) == 0.5  # b is 6th
    assert recall_at_k([], {"a"}, k=5) == 0.0


def test_reciprocal_rank_uses_the_first_right_chunk():
    assert reciprocal_rank(["a", "b"], {"a"}) == 1.0
    assert reciprocal_rank(["x", "y", "a"], {"a"}) == pytest.approx(1 / 3)
    assert reciprocal_rank(["x", "a", "b"], {"a", "b"}) == 0.5   # only the first one counts
    assert reciprocal_rank(["x"] * 10 + ["a"], {"a"}) == 0.0      # 11th is outside the top 10
