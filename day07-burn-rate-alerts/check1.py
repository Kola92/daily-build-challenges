"""Step 1 check: the traffic file and the window maths."""
import random
from gen import make_traffic, OUTAGE, is_daytime
from burn import Windows, BUDGET

results = []


def check(label, ok, detail=''):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f'  ({detail})' if detail else ''))


rows = make_traffic()
check('4 days of minutes', len(rows) == 5760, f'{len(rows)} rows')

day = [t for m, t, _ in rows if is_daytime(m)]
night = [t for m, t, _ in rows if not is_daytime(m)]
check('daytime is about 300 req/min, night about 3',
      280 < sum(day) / len(day) < 320 and 2 < sum(night) / len(night) < 4,
      f'day {sum(day) / len(day):.0f}, night {sum(night) / len(night):.1f}')
check('every request fails during the outage', all(rows[m][2] == rows[m][1] for m in OUTAGE))

w = Windows(rows)
rng = random.Random(1)
ok = True
for _ in range(300):
    minute = rng.randrange(len(rows))
    for width in (5, 30, 60, 360, 4320):
        lo = max(0, minute + 1 - width)
        naive = (sum(r[1] for r in rows[lo:minute + 1]), sum(r[2] for r in rows[lo:minute + 1]))
        ok = ok and w.sums(minute, width) == naive
check('prefix-sum windows match re-summing the rows (300 random spots x 5 widths)', ok)

five = Windows([(m, 1, 0) for m in range(100)])
check('a 5-minute window holds exactly 5 minutes', five.sums(50, 5) == (5, 0), f'{five.sums(50, 5)}')

# One quiet minute (1 request, 1 error) next to one busy minute (300 requests, 0 errors)
uneven = [(0, 1, 1), (1, 300, 0)]
sum_of = Windows(uneven).burn(1, 2)[0]
avg_of = sum(e / t for _, t, e in uneven) / len(uneven) / BUDGET
check('sum(errors)/sum(total) is not the same as averaging per-minute ratios',
      round(sum_of, 1) == 3.3 and round(avg_of) == 500, f'burn {sum_of:.1f} vs {avg_of:.0f}')

clean = Windows(make_traffic(outage=False, leak_start=None, burst=False))
base = clean.burn(1439, 1440)[0]
check('a normal day burns about 0.2 (0.02% errors / 0.1% budget)', 0.19 < base < 0.21, f'burn {base:.2f}')

print(f'\n{sum(results)}/{len(results)} checks passed')
