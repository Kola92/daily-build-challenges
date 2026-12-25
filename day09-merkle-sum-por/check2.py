"""Step 2 checks: prove and verify. Run: python check2.py"""
import random

from por import build, load_csv, prove, verify

ACCOUNTS = load_csv('accounts.csv')
tree = build(ACCOUNTS, random.Random(1))
ROOT_HASH, ROOT_SUM = tree.root
passed = 0
checks = 0


def check(name, fn):
    global passed, checks
    checks += 1
    try:
        ok = fn()
    except Exception as e:
        ok = False
        name += f'  ({type(e).__name__}: {e})'
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}")


def ok(user_id, balance=None, salt=None, proof=None, root_sum=ROOT_SUM, as_user=None):
    """verify() with one thing changed from the honest proof."""
    s, b, p = prove(tree, user_id)
    return verify(ROOT_HASH, root_sum, as_user or user_id,
                  b if balance is None else balance,
                  s if salt is None else salt,
                  p if proof is None else proof)


def flip_first_side(proof):
    (h, s, side), rest = proof[0], proof[1:]
    return [(h, s, 'R' if side == 'L' else 'L')] + rest


def one_account():
    t = build([('ada', 500)])
    salt, balance, proof = prove(t, 'ada')
    return proof == [] and verify(*t.root, 'ada', balance, salt, proof)


def unknown_raises():
    try:
        prove(tree, 'zainab')
    except KeyError:
        return True
    return False


check('all 7 customers verify', lambda: all(ok(u) for u, _ in ACCOUNTS))
check('each proof has 3 siblings (8 leaves = 3 levels up)',
      lambda: all(len(prove(tree, u)[2]) == 3 for u, _ in ACCOUNTS))
check('dayo claims 1 kobo more: fails', lambda: not ok('dayo', balance=4501))
check('dayo with a wrong salt: fails', lambda: not ok('dayo', salt=bytes(32)))
check("bayo uses ada's proof and balance: fails", lambda: not ok('ada', as_user='bayo'))
check('right hash, total 1 kobo lower: fails', lambda: not ok('dayo', root_sum=ROOT_SUM - 1))
check('a sibling put on the wrong side: fails',
      lambda: not ok('dayo', proof=flip_first_side(prove(tree, 'dayo')[2])))
check('1 account: an empty proof verifies', one_account)
check('unknown customer: prove() raises KeyError', unknown_raises)

print(f'\n{passed}/{checks} passed')
