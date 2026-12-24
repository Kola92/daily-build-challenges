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


def budget_report(rows, period_days=30):
    """Error budget for a 30-day SLO period, judged from the data we have.

    Volume for the whole period is estimated from this file's average per minute.
    Burn 1 spends the whole budget in period_days * 24 hours, so at burn b
    the remaining share lasts remaining * period_hours / b hours.
    """
    w = Windows(rows)
    minutes = len(rows)
    period_minutes = period_days * 1440
    allowed = BUDGET * w.total[-1] / minutes * period_minutes  # errors the period may have
    spent = w.errors[-1] / allowed
    out_at = next((m for m in range(minutes) if w.errors[m + 1] >= allowed), None)
    burn_6h, _ = w.burn(minutes - 1, 360)
    remaining = max(0.0, 1 - spent)
    hours_left = remaining * period_days * 24 / burn_6h if remaining and burn_6h else None
    return {'allowed': allowed, 'spent': spent, 'remaining': remaining,
            'burn_6h': burn_6h, 'hours_left': hours_left, 'out_at': out_at}


def print_budget(report):
    print(f"\nError budget (30 days, about {report['allowed']:.0f} failed requests allowed): "
          f"{report['spent']:.0%} spent, {report['remaining']:.0%} left")
    if report['out_at'] is not None:
        print(f"Budget exhausted at {when(report['out_at'])}; the 6h burn is still {report['burn_6h']:.1f}")
    elif report['hours_left'] is not None:
        print(f"At the current 6h burn of {report['burn_6h']:.1f}, the budget is exhausted in {report['hours_left']:.0f} hours")
    else:
        print('Nothing is burning the budget right now')


if __name__ == '__main__':
    import time
    start = time.perf_counter()
    rows = read_csv()
    for minute, rule, state, long_burn, short_burn in evaluate(rows):
        print(f'{minute:>5}  {when(minute)}  {rule:<11} {state:<8}  long {long_burn:7.1f}  short {short_burn:7.1f}')
    print(f'\n{len(rows)} minutes evaluated in {time.perf_counter() - start:.3f} s')
    print_budget(budget_report(rows))
