"""The drop's acceptance criteria as a unittest suite. Run: python -m unittest -v"""
import random
import time
import unittest

from burn import BUDGET, Windows, evaluate, read_csv
from gen import MINUTES_PER_DAY, make_traffic


def first(events, rule, state):
    return next((m for m, r, s, *_ in events if r == rule and s == state), None)


def pages(events):
    return [e for e in events if e[1] != 'budget-leak' and e[2] == 'FIRING']


class TestWindows(unittest.TestCase):
    def test_prefix_sums_match_re_summing(self):
        rows = make_traffic()
        w = Windows(rows)
        rng = random.Random(2)
        for _ in range(200):
            minute = rng.randrange(len(rows))
            for width in (5, 30, 60, 360, 4320):
                lo = max(0, minute + 1 - width)
                part = rows[lo:minute + 1]
                self.assertEqual(w.sums(minute, width), (sum(r[1] for r in part), sum(r[2] for r in part)))

    def test_burn_is_ratio_of_sums_not_average_of_ratios(self):
        # A quiet minute (1 request, 1 error) next to a busy one (300 requests, 0 errors)
        uneven = [(0, 1, 1), (1, 300, 0)]
        ratio_of_sums = Windows(uneven).burn(1, 2)[0]
        average_of_ratios = sum(e / t for _, t, e in uneven) / len(uneven) / BUDGET
        self.assertAlmostEqual(ratio_of_sums, 1 / 301 / BUDGET)
        self.assertAlmostEqual(average_of_ratios, 500)
        self.assertGreater(average_of_ratios, 100 * ratio_of_sums)


class TestOutage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = list(evaluate(make_traffic(leak_start=None, burst=False)))

    def test_pages_within_2_minutes(self):
        self.assertLessEqual(first(self.events, 'fast-burn', 'FIRING'), 600 + 2)

    def test_resolves_within_6_minutes_of_recovery(self):
        self.assertLessEqual(first(self.events, 'fast-burn', 'RESOLVED'), 620 + 6)


class TestLeak(unittest.TestCase):
    START = 3 * MINUTES_PER_DAY  # 3 clean days first, so the 3-day window is full

    @classmethod
    def setUpClass(cls):
        cls.events = list(evaluate(make_traffic(outage=False, burst=False, leak_start=cls.START)))

    def test_never_pages(self):
        self.assertEqual(pages(self.events), [])

    def test_opens_a_ticket_14_to_15_hours_in(self):
        hours = (first(self.events, 'budget-leak', 'FIRING') - self.START) / 60
        self.assertTrue(14 <= hours <= 15.5, f'{hours:.1f} h')


class TestNightBurst(unittest.TestCase):
    def test_does_not_page(self):
        self.assertEqual(pages(list(evaluate(make_traffic(outage=False, leak_start=None)))), [])

    def test_would_page_without_the_minimum_request_guard(self):
        events = list(evaluate(make_traffic(outage=False, leak_start=None), min_requests=0))
        self.assertEqual(first(events, 'fast-burn', 'FIRING'), 2 * MINUTES_PER_DAY + 3 * 60)


class TestFullFile(unittest.TestCase):
    def test_runs_in_under_1_second(self):
        start = time.perf_counter()
        list(evaluate(read_csv()))
        self.assertLess(time.perf_counter() - start, 1.0)

    def test_pages_only_for_the_outage(self):
        late = [e for e in pages(list(evaluate(read_csv()))) if e[0] > 700]
        self.assertEqual(late, [])


if __name__ == '__main__':
    unittest.main()
