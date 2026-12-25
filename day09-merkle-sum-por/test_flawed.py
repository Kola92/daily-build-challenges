"""Stretch tests. Run: python -m unittest -v"""
import unittest

from flawed import parent_flawed, run
from por import load_csv, parent

ACCOUNTS = load_csv('accounts.csv')


class TestFlawedTree(unittest.TestCase):
    def test_flawed_tree_hides_money_and_every_proof_still_verifies(self):
        real, published, passed, everyone = run(parent_flawed, ACCOUNTS)
        self.assertLess(published, real)
        self.assertEqual(sorted(passed), sorted(everyone))

    def test_fixed_tree_catches_the_same_cheat(self):
        real, published, passed, everyone = run(parent, ACCOUNTS)
        self.assertLess(published, real)
        self.assertLess(len(passed), len(everyone))   # at least one customer sees it


if __name__ == '__main__':
    unittest.main()
