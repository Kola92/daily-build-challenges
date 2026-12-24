"""Step 1 check: the three metrics on hand-worked cases."""
import math
from metrics import recall_at_k, mrr_at_k, ndcg_at_k

results = []


def check(label, ok, detail=''):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f'  ({detail})' if detail else ''))


ranked = ['d3', 'd1', 'd2']
rels = {'d1': 1}
check('the drop\'s case: MRR 0.5, Recall@1 = 0, Recall@2 = 1',
      mrr_at_k(ranked, rels, 10) == 0.5 and recall_at_k(ranked, rels, 1) == 0 and recall_at_k(ranked, rels, 2) == 1,
      f'MRR {mrr_at_k(ranked, rels, 10)}, R@1 {recall_at_k(ranked, rels, 1)}, R@2 {recall_at_k(ranked, rels, 2)}')

dupes = ['d1', 'd1', 'd1']
two = {'d1': 1, 'd2': 1}
check('a doc listed 3 times counts once: Recall@3 = 0.5', recall_at_k(dupes, two, 3) == 0.5,
      f'{recall_at_k(dupes, two, 3)}')
check('duplicates can\'t push nDCG above 1', ndcg_at_k(dupes, two, 3) <= 1, f'{ndcg_at_k(dupes, two, 3):.3f}')

graded = {'doc_7': 2, 'doc_3': 1}
best = ndcg_at_k(['doc_7', 'doc_3'], graded, 10)
swapped = ndcg_at_k(['doc_3', 'doc_7'], graded, 10)
check('perfect order scores nDCG 1.0', math.isclose(best, 1.0), f'{best:.3f}')
check('the "answers it" doc at rank 2 scores less', round(swapped, 3) == 0.86, f'{swapped:.3f}')

check('relevant doc below the cut-off scores 0 on all three',
      (recall_at_k(['x', 'y', 'z', 'd1'], rels, 3), mrr_at_k(['x', 'y', 'z', 'd1'], rels, 3),
       ndcg_at_k(['x', 'y', 'z', 'd1'], rels, 3)) == (0, 0, 0))
check('no relevant docs gives None, not 0', recall_at_k(['d1'], {}, 5) is None and ndcg_at_k(['d1'], {'d1': 0}, 5) is None)

# "Can I reverse a transfer to the wrong account?" needs the reversal policy AND the dispute timeline
need_both = {'reversal_policy': 2, 'dispute_timeline': 2}
answer = ['reversal_policy', 'card_fees', 'atm_limits']
check('two-doc question with only one found: MRR 1.0 but Recall@3 only 0.5',
      mrr_at_k(answer, need_both, 3) == 1.0 and recall_at_k(answer, need_both, 3) == 0.5)

print(f'\n{sum(results)}/{len(results)} checks passed')
