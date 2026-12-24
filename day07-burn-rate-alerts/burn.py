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
