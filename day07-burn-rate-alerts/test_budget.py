"""Stretch goal: error budget left, and when it runs out."""
import unittest

from burn import budget_report, read_csv
from gen import MINUTES_PER_DAY, make_traffic


class TestBudget(unittest.TestCase):
    def test_full_file_has_spent_the_whole_budget(self):
        report = budget_report(read_csv())
        self.assertGreater(report['spent'], 1.0)
        self.assertIsNotNone(report['out_at'])
        self.assertIsNone(report['hours_left'])

    def test_projection_follows_the_burn_arithmetic(self):
        report = budget_report(make_traffic(outage=False, burst=False, leak_start=3 * MINUTES_PER_DAY))
        expected = report['remaining'] * 30 * 24 / report['burn_6h']
        self.assertAlmostEqual(report['hours_left'], expected)
        self.assertTrue(110 < report['hours_left'] < 125, f"{report['hours_left']:.0f} h")


if __name__ == '__main__':
    unittest.main()
