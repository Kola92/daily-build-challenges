"""Step 2 check: scoring whole runs from files."""
import subprocess
import sys

from eval_retrieval import load_golden, load_run, mean, score_run

results = []


def check(label, ok, detail=''):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f'  ({detail})' if detail else ''))


golden = load_golden('golden.jsonl')
base, missing, unscorable = score_run(golden, load_run('runs/baseline.jsonl'), 5)
check('12 golden queries: 11 scored, q12 left out (no relevant docs)',
      len(golden) == 12 and len(base) == 11 and unscorable == ['q12'], f'{len(base)} scored, left out {unscorable}')
check('q05 is missing from the baseline run: listed and scored 0',
      missing == ['q05'] and base.get('q05', {}).get('ndcg') == 0, f'missing {missing}')
total = sum(s['ndcg'] for s in base.values())
check('the mean divides by all 11 scored queries, missing one included',
      round(mean(base, 'ndcg'), 3) == round(total / 11, 3) == 0.796, f'mean nDCG@5 {mean(base, "ndcg"):.3f}')

cand, _, _ = score_run(golden, load_run('runs/candidate.jsonl'), 5)
check('candidate lists reversal-policy twice for q01: still only half the docs (Recall 0.5)',
      cand['q01']['recall'] == 0.5, f"{cand['q01']['recall']}")

out = subprocess.run([sys.executable, 'eval_retrieval.py', 'score', 'golden.jsonl', 'runs/baseline.jsonl', '--k', '5'],
                     capture_output=True, text=True)
check('the CLI runs, exits 0 and prints the means', out.returncode == 0 and 'mean over 11 queries' in out.stdout,
      f'exit {out.returncode}')

print(f'\n{sum(results)}/{len(results)} checks passed')
