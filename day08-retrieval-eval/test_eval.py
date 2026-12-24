"""The drop's acceptance criteria as a unittest suite. Run: python -m unittest -v"""
import math
import subprocess
import sys
import unittest

from eval_retrieval import load_golden, load_run, mean, ndcg_deltas, paired_bootstrap, score_run
from metrics import mrr_at_k, ndcg_at_k, recall_at_k


class TestMetrics(unittest.TestCase):
    def test_drops_hand_worked_case(self):
        ranked, rels = ['d3', 'd1', 'd2'], {'d1': 1}
        self.assertEqual(mrr_at_k(ranked, rels, 10), 0.5)
        self.assertEqual(recall_at_k(ranked, rels, 1), 0)
        self.assertEqual(recall_at_k(ranked, rels, 2), 1)

    def test_duplicates_do_not_inflate_recall(self):
        self.assertEqual(recall_at_k(['d1', 'd1', 'd1'], {'d1': 1, 'd2': 1}, 3), 0.5)
        self.assertLessEqual(ndcg_at_k(['d1', 'd1', 'd1'], {'d1': 1, 'd2': 1}, 3), 1.0)

    def test_perfect_order_is_ndcg_1(self):
        self.assertTrue(math.isclose(ndcg_at_k(['a', 'b'], {'a': 2, 'b': 1}, 10), 1.0))

    def test_mrr_can_be_perfect_while_half_the_answer_is_missing(self):
        rels = {'reversal-policy': 2, 'dispute-timeline': 2}
        ranked = ['reversal-policy', 'card-fees', 'atm-limits']
        self.assertEqual(mrr_at_k(ranked, rels, 3), 1.0)
        self.assertEqual(recall_at_k(ranked, rels, 3), 0.5)


class TestScoring(unittest.TestCase):
    GOLDEN = {
        'q1': {'query': 'a', 'relevant': {'d1': 1}},
        'q2': {'query': 'b', 'relevant': {'d2': 1}},
        'q3': {'query': 'c', 'relevant': {}},
    }

    def test_missing_qid_scores_zero_and_lowers_the_mean(self):
        full, _, _ = score_run(self.GOLDEN, {'q1': ['d1'], 'q2': ['d2']}, 10)
        partial, missing, _ = score_run(self.GOLDEN, {'q1': ['d1']}, 10)
        self.assertEqual(missing, ['q2'])
        self.assertEqual(partial['q2']['ndcg'], 0)
        self.assertLess(mean(partial, 'ndcg'), mean(full, 'ndcg'))
        self.assertEqual(mean(partial, 'ndcg'), 0.5)

    def test_queries_without_relevant_docs_are_left_out_and_listed(self):
        per_query, _, unscorable = score_run(self.GOLDEN, {'q1': ['d1'], 'q2': ['d2'], 'q3': ['d9']}, 10)
        self.assertEqual(unscorable, ['q3'])
        self.assertNotIn('q3', per_query)


class TestCompare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        golden = load_golden('golden.jsonl')
        cls.deltas = ndcg_deltas(golden, load_run('runs/baseline.jsonl'), load_run('runs/candidate.jsonl'), 5)

    def test_same_inputs_and_seed_give_the_same_interval(self):
        self.assertEqual(paired_bootstrap(self.deltas, 2000, 7), paired_bootstrap(self.deltas, 2000, 7))

    def test_interval_contains_the_mean_delta(self):
        lo, hi = paired_bootstrap(self.deltas)
        self.assertTrue(lo <= sum(self.deltas.values()) / len(self.deltas) <= hi)

    @staticmethod
    def gate(candidate):
        return subprocess.run([sys.executable, 'eval_retrieval.py', 'compare', 'golden.jsonl',
                               'runs/baseline.jsonl', candidate, '--k', '5'], capture_output=True).returncode

    def test_gate_passes_a_change_that_might_be_noise(self):
        self.assertEqual(self.gate('runs/candidate.jsonl'), 0)

    def test_gate_fails_a_clear_regression(self):
        self.assertEqual(self.gate('runs/broken.jsonl'), 1)


if __name__ == '__main__':
    unittest.main()
