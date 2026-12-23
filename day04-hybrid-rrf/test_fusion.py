import pytest

from fusion import rrf, rrf_scores


def test_doc_in_only_one_list_still_counts():
    # c only appears in the second list, at rank 1: it gets 1/61 and nothing else.
    scores, _ = rrf_scores([["a", "b"], ["c"]])
    assert set(scores) == {"a", "b", "c"}
    assert scores["c"] == pytest.approx(1 / 61)


def test_doc_in_both_lists_beats_doc_ranked_first_in_one():
    # X is 1st for BM25 and missing from dense. Y is 5th in both.
    bm25 = ["X", "p", "q", "r", "Y"]
    dense = ["s", "t", "u", "v", "Y"]
    scores, _ = rrf_scores([bm25, dense])
    assert scores["X"] == pytest.approx(1 / 61)   # about 0.0164
    assert scores["Y"] == pytest.approx(2 / 65)   # about 0.0308
    assert rrf([bm25, dense]).index("Y") < rrf([bm25, dense]).index("X")


def test_ties_break_the_same_way_every_time():
    # a and b both score exactly 1/61 and both have best rank 1: the id decides.
    assert rrf([["a"], ["b"]]) == ["a", "b"]
    assert rrf([["b"], ["a"]]) == ["a", "b"]  # list order doesn't change the result


def test_tie_prefers_the_better_single_rank():
    # k=0 makes an exact tie easy to build: m is 2nd in both lists (1/2 + 1/2 = 1),
    # n and x are each 1st in one list (1/1 = 1). All three score 1.
    # n and x were ranked 1st somewhere, so they beat m; between them the id decides.
    assert rrf([["n", "m"], ["x", "m"]], k=0) == ["n", "x", "m"]


def test_empty_inputs():
    assert rrf([]) == []
    assert rrf([[], []]) == []
    assert rrf([["a"], []]) == ["a"]


def test_top_n():
    lists = [["a", "b", "c", "d"], ["d", "c", "b", "a"]]
    assert len(rrf(lists, top_n=2)) == 2
    assert len(rrf(lists, top_n=None)) == 4


def test_small_k_lets_a_single_first_place_win():
    # Same X and Y as above. With k=1, first place is worth 1/2 and fifth only 1/6,
    # so X (0.5) now beats Y (2/6 = 0.33). k controls how much top ranks dominate.
    bm25 = ["X", "p", "q", "r", "Y"]
    dense = ["s", "t", "u", "v", "Y"]
    assert rrf([bm25, dense], k=1)[0] == "X"


def test_no_weights_is_plain_rrf():
    lists = [["a", "b", "c"], ["c", "a", "d"]]
    assert rrf(lists) == rrf(lists, weights=[1.0, 1.0])


def test_weight_zero_ignores_that_list():
    assert rrf([["a", "b"], ["z", "y"]], weights=[1.0, 0.0])[:2] == ["a", "b"]


def test_heavier_weight_changes_the_winner():
    # Equal weights: a (1st, 3rd) and b (3rd, 1st) tie, and the id picks a.
    # Weight the second list double and its favourite, b, wins.
    lists = [["a", "x", "b"], ["b", "y", "a"]]
    assert rrf(lists)[0] == "a"
    assert rrf(lists, weights=[1.0, 2.0])[0] == "b"


def test_weights_must_match_the_number_of_lists():
    with pytest.raises(ValueError):
        rrf([["a"], ["b"]], weights=[1.0])
