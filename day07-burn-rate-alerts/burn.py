"""Burn-rate SLO alert evaluator over per-minute traffic."""
import csv

SLO = 0.999
BUDGET = 1 - SLO  # 0.1% of requests may fail


def read_csv(path='traffic.csv'):
    with open(path, newline='') as f:
        return [(int(r['minute']), int(r['total']), int(r['errors'])) for r in csv.DictReader(f)]


class Windows:
    """Prefix sums: any window's total and errors in O(1), however wide the window."""

    def __init__(self, rows):
        self.total = [0]
        self.errors = [0]
        for _, total, errors in rows:
            self.total.append(self.total[-1] + total)
            self.errors.append(self.errors[-1] + errors)

    def sums(self, minute, width):
        """(total, errors) for the `width` minutes ending at `minute`, that minute included."""
        lo = max(0, minute + 1 - width)
        hi = minute + 1
        return self.total[hi] - self.total[lo], self.errors[hi] - self.errors[lo]

    def burn(self, minute, width):
        """(burn rate, requests) for the window. Burn = sum(errors) / sum(total) / budget."""
        total, errors = self.sums(minute, width)
        return (errors / total / BUDGET if total else 0.0), total

# name, long window, short window (minutes), burn threshold, severity
RULES = [
    ('fast-burn', 60, 5, 14.4, 'page'),
    ('slow-burn', 360, 30, 6.0, 'page'),
    ('budget-leak', 3 * 1440, 360, 1.0, 'ticket'),
]


def evaluate(rows, rules=RULES, min_requests=200):
    """Yields (minute, rule, FIRING|RESOLVED, long_burn, short_burn) on every state change."""
    w = Windows(rows)
    firing = {name: False for name, *_ in rules}
    for minute in range(len(rows)):
        for name, long_w, short_w, threshold, _ in rules:
            long_burn, long_n = w.burn(minute, long_w)
            short_burn, short_n = w.burn(minute, short_w)
            enough = long_n >= min_requests and short_n >= min_requests
            on = enough and long_burn > threshold and short_burn > threshold
            if on != firing[name]:
                firing[name] = on
                yield minute, name, 'FIRING' if on else 'RESOLVED', long_burn, short_burn


def when(minute):
    return f'day {minute // 1440 + 1} {minute % 1440 // 60:02d}:{minute % 60:02d}'


if __name__ == '__main__':
    import time
    start = time.perf_counter()
    rows = read_csv()
    for minute, rule, state, long_burn, short_burn in evaluate(rows):
        print(f'{minute:>5}  {when(minute)}  {rule:<11} {state:<8}  long {long_burn:7.1f}  short {short_burn:7.1f}')
    print(f'\n{len(rows)} minutes evaluated in {time.perf_counter() - start:.3f} s')
