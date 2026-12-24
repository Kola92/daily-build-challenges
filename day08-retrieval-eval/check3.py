"""Step 3 check: comparing two runs, and gating a change on the bootstrap interval."""
import subprocess
import sys

from eval_retrieval import load_golden, load_run, ndcg_deltas, paired_bootstrap

results = []


def check(label, ok, detail=''):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f'  ({detail})' if detail else ''))


golden = load_golden('golden.jsonl')
deltas = ndcg_deltas(golden, load_run('runs/baseline.jsonl'), load_run('runs/candidate.jsonl'), 5)
check('one delta per scored query, q05 gains +1.000 (baseline never answered it)',
      len(deltas) == 11 and deltas['q05'] == 1.0, f"{len(deltas)} deltas, q05 {deltas['q05']:+.3f}")
worst = min(deltas, key=deltas.get)
check('worst regression is q11, the POS dispute', worst == 'q11' and round(deltas['q11'], 3) == -0.67,
      f'{worst} {deltas[worst]:+.3f}')

mean_delta = sum(deltas.values()) / len(deltas)
lo, hi = paired_bootstrap(deltas)
check('candidate is +0.065 on average, but the 95% interval crosses zero', round(mean_delta, 3) == 0.065 and lo < 0 < hi,
      f'mean {mean_delta:+.3f}, CI [{lo:+.3f}, {hi:+.3f}]')
check('same inputs and seed give the same interval every time',
      paired_bootstrap(deltas) == paired_bootstrap(deltas) == (lo, hi))


def run(*args):
    return subprocess.run([sys.executable, 'eval_retrieval.py', 'compare', 'golden.jsonl', *args, '--k', '5'],
                          capture_output=True, text=True).returncode


check('the gate passes the candidate (exit 0)', run('runs/baseline.jsonl', 'runs/candidate.jsonl') == 0)
check('the gate fails a clearly broken run (exit 1)', run('runs/baseline.jsonl', 'runs/broken.jsonl') == 1)

print(f'\n{sum(results)}/{len(results)} checks passed')
