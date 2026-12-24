"""Step 1 checks: build the tree. Run: python check1.py"""
import random

from por import build, load_csv

ACCOUNTS = load_csv('accounts.csv')
TOTAL = sum(b for _, b in ACCOUNTS)
passed = 0
checks = 0


def check(name, fn):
    global passed, checks
    checks += 1
    try:
        ok = fn()
    except Exception as e:  # a crash counts as a FAIL, not a stopped script
        ok = False
        name += f'  ({type(e).__name__}: {e})'
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}")


def raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


tree = build(ACCOUNTS, random.Random(1))
check(f'7 accounts: root sum equals the CSV total ({TOTAL})', lambda: tree.root[1] == TOTAL)
check('7 accounts pad to 8 leaves, 4 levels', lambda: (len(tree.levels[0]), len(tree.levels)) == (8, 4))
check('same seed gives the same root', lambda: build(ACCOUNTS, random.Random(1)).root == tree.root)
check('new salts change the root hash, not the sum',
      lambda: build(ACCOUNTS, random.Random(2)).root[0] != tree.root[0]
      and build(ACCOUNTS, random.Random(2)).root[1] == TOTAL)
check('one balance up by 1 kobo changes the root hash',
      lambda: build([(u, b + (u == 'dayo')) for u, b in ACCOUNTS], random.Random(1)).root[0] != tree.root[0])
check('negative balance is refused', lambda: raises(lambda: build([('mallory', -50_000_000_000)])))
check('duplicate user_id is refused', lambda: raises(lambda: build([('ada', 1), ('ada', 2)])))
check('decimal amount is refused', lambda: raises(lambda: build([('ada', 12.50)])))
check('1 account: the root is that leaf, sum = its balance',
      lambda: len(build([('ada', 500)]).levels) == 1 and build([('ada', 500)]).root[1] == 500)
check('0 accounts: root sum 0, nobody in the index',
      lambda: build([]).root[1] == 0 and build([]).index == {})

print(f'\n{passed}/{checks} passed')
