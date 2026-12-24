"""Writes traffic.csv: 4 days of per-minute traffic with three problems injected."""
import csv
import random

MINUTES_PER_DAY = 1440
DAYS = 4
OUTAGE = range(600, 620)                     # day 1, 10:00 to 10:19: every request fails
LEAK_START = MINUTES_PER_DAY                 # day 2, 00:00: 0.5% fail from here to the end
BURST_MINUTE = 2 * MINUTES_PER_DAY + 3 * 60  # day 3, 03:00: 5 errors in one quiet minute
BASE_ERROR = 0.0002                          # 0.02% of requests fail normally
LEAK_ERROR = 0.005                           # 0.5% during the leak


def is_daytime(minute):
    return 7 <= (minute % MINUTES_PER_DAY) // 60 < 23


def make_traffic(seed=7, outage=True, leak_start=LEAK_START, burst=True, days=DAYS):
    """Returns [(minute, total, errors), ...].

    The request volume is random, but errors follow the error rate exactly
    (fractions carry over to the next minute), so every run sees the same burn rates.
    """
    rng = random.Random(seed)
    rows = []
    owed = 0.0
    for minute in range(days * MINUTES_PER_DAY):
        total = rng.randint(270, 330) if is_daytime(minute) else rng.randint(1, 5)
        leaking = leak_start is not None and minute >= leak_start
        owed += total * (LEAK_ERROR if leaking else BASE_ERROR)
        errors = int(owed)
        owed -= errors
        if outage and minute in OUTAGE:
            errors = total
        if burst and minute == BURST_MINUTE:
            total, errors = max(total, 5), 5
        rows.append((minute, total, errors))
    return rows


def write_csv(rows, path='traffic.csv'):
    with open(path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['minute', 'total', 'errors'])
        writer.writerows(rows)


if __name__ == '__main__':
    rows = make_traffic()
    write_csv(rows)
    print(f'wrote traffic.csv: {len(rows)} rows, '
          f'{sum(r[1] for r in rows)} requests, {sum(r[2] for r in rows)} errors')
