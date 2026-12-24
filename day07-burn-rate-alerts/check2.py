"""Step 2 check: the three rules on the outage, alone and in the full file."""
import time
from gen import make_traffic
from burn import evaluate, read_csv

results = []


def check(label, ok, detail=''):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f'  ({detail})' if detail else ''))


def first(events, rule, state):
    return next((m for m, r, s, *_ in events if r == rule and s == state), None)


# Outage only: 10:00 to 10:19 on day 1, so minute 620 is the first good minute
events = list(evaluate(make_traffic(leak_start=None, burst=False)))
fired = first(events, 'fast-burn', 'FIRING')
check('the outage pages within 2 minutes (fast-burn)', fired is not None and fired <= 601, f'minute {fired}')
cleared = first(events, 'fast-burn', 'RESOLVED')
check('fast-burn resolves within 6 minutes of recovery', cleared is not None and cleared <= 626, f'minute {cleared}')
slow = first(events, 'slow-burn', 'RESOLVED')
check('slow-burn also pages and resolves within 31 minutes', slow is not None and slow <= 651, f'minute {slow}')
pages = [e for e in events if e[1] != 'budget-leak' and e[2] == 'FIRING']
check('nothing else pages', len(pages) == 2, f'{len(pages)} pages')

start = time.perf_counter()
full = list(evaluate(read_csv()))
took = time.perf_counter() - start
check('the full file runs in under 1 second', took < 1, f'{took:.3f} s')

print(f'\n{sum(results)}/{len(results)} checks passed')
