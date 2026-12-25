"""The drop's acceptance criteria as a unittest suite. Run: python -m unittest -v"""
import random
import unittest

from por import build, load_csv, prove, verify

ACCOUNTS = load_csv('accounts.csv')


class TestBuild(unittest.TestCase):
    def test_root_sum_equals_csv_total(self):
        tree = build(ACCOUNTS)
        self.assertEqual(tree.root[1], sum(b for _, b in ACCOUNTS))

    def test_fresh_salts_every_build_same_total(self):
        a, b = build(ACCOUNTS), build(ACCOUNTS)
        self.assertNotEqual(a.root[0], b.root[0])
        self.assertEqual(a.root[1], b.root[1])

    def test_bad_input_is_refused(self):
        for accounts in ([('mallory', -1)], [('ada', 1), ('ada', 2)], [('ada', 12.5)], [('', 5)]):
            with self.subTest(accounts=accounts):
                with self.assertRaises(ValueError):
                    build(accounts)

    def test_one_account(self):
        tree = build([('ada', 500)])
        salt, balance, proof = prove(tree, 'ada')
        self.assertEqual(proof, [])
        self.assertTrue(verify(*tree.root, 'ada', balance, salt, proof))

    def test_zero_accounts_means_total_zero_and_nobody_to_prove(self):
        tree = build([])
        self.assertEqual(tree.root[1], 0)
        with self.assertRaises(KeyError):
            prove(tree, 'ada')


class TestVerify(unittest.TestCase):
    def setUp(self):
        self.tree = build(ACCOUNTS, random.Random(7))
        self.root = self.tree.root
        self.salt, self.balance, self.proof = prove(self.tree, 'dayo')

    def check(self, proof=None, balance=None, root_sum=None):
        return verify(self.root[0], self.root[1] if root_sum is None else root_sum, 'dayo',
                      self.balance if balance is None else balance, self.salt,
                      self.proof if proof is None else proof)

    def test_every_customer_verifies(self):
        for user_id, _ in ACCOUNTS:
            with self.subTest(user=user_id):
                salt, balance, proof = prove(self.tree, user_id)
                self.assertTrue(verify(*self.root, user_id, balance, salt, proof))

    def test_one_kobo_more_fails(self):
        self.assertFalse(self.check(balance=self.balance + 1))

    def test_sibling_sum_moved_to_another_level_fails(self):
        p = list(self.proof)
        (h0, s0, d0), (h2, s2, d2) = p[0], p[2]
        p[0], p[2] = (h0, s2, d0), (h2, s0, d2)
        self.assertFalse(self.check(proof=p))

    def test_negative_sibling_sum_returns_false(self):
        h, _, side = self.proof[0]
        self.assertIs(self.check(proof=[(h, -100, side)] + self.proof[1:]), False)

    def test_lower_published_total_fails(self):
        self.assertFalse(self.check(root_sum=self.root[1] - 1))


if __name__ == '__main__':
    unittest.main()
