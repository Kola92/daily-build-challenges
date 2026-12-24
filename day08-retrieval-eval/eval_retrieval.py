"""Score retrieval runs against a golden set. Usage:
    python eval_retrieval.py score golden.jsonl runs/baseline.jsonl [--k 10]
    python eval_retrieval.py compare golden.jsonl runs/baseline.jsonl runs/candidate.jsonl [--k 10]
"""
import argparse
import json
import random
import sys

from metrics import mrr_at_k, ndcg_at_k, recall_at_k


def load_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def load_golden(path):
    """qid -> {'query': ..., 'relevant': {doc: grade}}, in file order."""
    return {row['qid']: row for row in load_jsonl(path)}


def load_run(path):
    """qid -> ranked list of doc IDs."""
    return {row['qid']: row['ranked'] for row in load_jsonl(path)}


def score_run(golden, run, k):
    """Returns (per_query, missing, unscorable).

    per_query: qid -> {'recall', 'mrr', 'ndcg'} for every golden query with relevant docs.
    missing: golden qids the run never answered. They score 0, they are NOT skipped.
    unscorable: golden qids with no relevant docs. Left out of the means.
    """
    per_query, missing, unscorable = {}, [], []
    for qid, row in golden.items():
        rels = row['relevant']
        if not any(grade > 0 for grade in rels.values()):
            unscorable.append(qid)
            continue
        if qid not in run:
            missing.append(qid)
        ranked = run.get(qid, [])
        per_query[qid] = {
            'recall': recall_at_k(ranked, rels, k),
            'mrr': mrr_at_k(ranked, rels, k),
            'ndcg': ndcg_at_k(ranked, rels, k),
        }
    return per_query, missing, unscorable


def mean(per_query, metric):
    values = [scores[metric] for scores in per_query.values()]
    return sum(values) / len(values) if values else 0.0


def cmd_score(args):
    golden = load_golden(args.golden)
    per_query, missing, unscorable = score_run(golden, load_run(args.run), args.k)
    k = args.k
    print(f"{'qid':<5} {'recall@' + str(k):>10} {'mrr@' + str(k):>8} {'ndcg@' + str(k):>8}  query")
    for qid, s in per_query.items():
        print(f"{qid:<5} {s['recall']:>10.3f} {s['mrr']:>8.3f} {s['ndcg']:>8.3f}  {golden[qid]['query']}")
    print(f"\nmean over {len(per_query)} queries: recall@{k} {mean(per_query, 'recall'):.3f}  "
          f"mrr@{k} {mean(per_query, 'mrr'):.3f}  ndcg@{k} {mean(per_query, 'ndcg'):.3f}")
    if missing:
        print(f"missing from the run, scored 0: {', '.join(missing)}")
    if unscorable:
        print(f"left out, no relevant docs: {', '.join(unscorable)}")
    return 0


def ndcg_deltas(golden, baseline, candidate, k):
    """qid -> candidate nDCG minus baseline nDCG, for every scored query."""
    base, _, _ = score_run(golden, baseline, k)
    cand, _, _ = score_run(golden, candidate, k)
    return {qid: cand[qid]['ndcg'] - base[qid]['ndcg'] for qid in base}


def paired_bootstrap(deltas, resamples=2000, seed=7):
    """95% interval for the mean delta. Resamples QUERIES, keeping each query's
    baseline and candidate together (paired), so hard and easy questions cancel out."""
    rng = random.Random(seed)
    values = list(deltas.values())
    n = len(values)
    means = sorted(sum(rng.choice(values) for _ in range(n)) / n for _ in range(resamples))
    return means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1]


def cmd_compare(args):
    golden = load_golden(args.golden)
    deltas = ndcg_deltas(golden, load_run(args.baseline), load_run(args.candidate), args.k)
    k = args.k
    print(f"{'qid':<5} {'delta nDCG@' + str(k):>14}  query")
    for qid, d in deltas.items():
        print(f"{qid:<5} {d:>+14.3f}  {golden[qid]['query']}")
    worst = sorted((d, qid) for qid, d in deltas.items() if d < 0)[:5]
    print('\n5 worst regressions:')
    for d, qid in worst:
        print(f"  {qid} {d:+.3f}  {golden[qid]['query']}")
    if not worst:
        print('  none')
    mean_delta = sum(deltas.values()) / len(deltas)
    lo, hi = paired_bootstrap(deltas, args.resamples, args.seed)
    print(f'\nmean delta nDCG@{k} {mean_delta:+.3f}, 95% CI [{lo:+.3f}, {hi:+.3f}] '
          f'({len(deltas)} queries, {args.resamples} resamples, seed {args.seed})')
    if hi < args.max_drop:
        print(f'FAIL: even the best case ({hi:+.3f}) is a drop bigger than {args.max_drop}')
        return 1
    print(f'OK: the upper bound {hi:+.3f} is not below {args.max_drop}')
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description='Score retrieval runs against a golden set.')
    sub = parser.add_subparsers(dest='command', required=True)
    score = sub.add_parser('score', help='score one run')
    score.add_argument('golden')
    score.add_argument('run')
    score.add_argument('--k', type=int, default=10)
    score.set_defaults(func=cmd_score)
    compare = sub.add_parser('compare', help='compare a candidate run against a baseline')
    compare.add_argument('golden')
    compare.add_argument('baseline')
    compare.add_argument('candidate')
    compare.add_argument('--k', type=int, default=10)
    compare.add_argument('--max-drop', type=float, default=-0.02)
    compare.add_argument('--resamples', type=int, default=2000)
    compare.add_argument('--seed', type=int, default=7)
    compare.set_defaults(func=cmd_compare)
    return parser


if __name__ == '__main__':
    args = build_parser().parse_args()
    sys.exit(args.func(args))
