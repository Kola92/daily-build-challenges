"""Step 3 check: the slow leak and the 3am blip, each on its own and in the full file."""
from gen import make_traffic, MINUTES_PER_DAY
from burn import evaluate, read_csv, when

results = []


def check(label, ok, detail=''):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f'  ({detail})' if detail else ''))


def pages(events):
    return [e for e in events if e[1] != 'budget-leak' and e[2] == 'FIRING']


def ticket_hours(events, leak_start):
    m = next((m for m, r, s, *_ in events if r == 'budget-leak' and s == 'FIRING'), None)
    return None if m is None else (m - leak_start) / 60


# The drop's case: the leak after 3 clean days, so the 3-day window is full of normal traffic
start = 3 * MINUTES_PER_DAY
leak = list(evaluate(make_traffic(outage=False, burst=False, leak_start=start)))
check('the 0.5% leak never pages', not pages(leak), f'{len(pages(leak))} pages')
hours = ticket_hours(leak, start)
check('and opens a ticket 14 to 15 hours in', hours is not None and 14 <= hours <= 15.5, f'{hours:.1f} h')

# The same leak starting on day 2: only 1 day of history, so the ticket comes sooner
early = list(evaluate(make_traffic(outage=False, burst=False)))
hours2 = ticket_hours(early, MINUTES_PER_DAY)
check('leak from day 2 (1 day of history): ticket sooner, still no page',
      not pages(early) and hours2 is not None and hours2 < 14, f'{hours2:.1f} h')

burst = list(evaluate(make_traffic(outage=False, leak_start=None)))
check('the 5-error burst at 03:00 does not page', not pages(burst), f'{len(pages(burst))} pages')

full = list(evaluate(read_csv()))
late = [f'{when(m)} {r}' for m, r, s, *_ in pages(full) if m > 700]
check('the full file pages only for the outage', not late, ', '.join(late) or 'none after day 1 10:00')

print(f'\n{sum(results)}/{len(results)} checks passed')
