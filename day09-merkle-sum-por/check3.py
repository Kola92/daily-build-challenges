"""Step 3 checks: attacks on a proof. verify() must say False, never crash.
Run: python check3.py"""
import random

from por import build, load_csv, prove, verify

ACCOUNTS = load_csv('accounts.csv')
tree = build(ACCOUNTS, random.Random(1))
ROOT_HASH, ROOT_SUM = tree.root
SALT, BALANCE, PROOF = prove(tree, 'dayo')   # 3 siblings: sums 0, 99250050, 325000024
passed = 0
checks = 0


def check(name, fn):
    global passed, checks
    checks += 1
    try:
        ok = fn()
    except Exception as e:  # a crash is a FAIL: a bad proof must get False, not a 500
        ok = False
        name += f'  ({type(e).__name__}: {e})'
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}")


def rejected(proof=PROOF, balance=BALANCE):
    return verify(ROOT_HASH, ROOT_SUM, 'dayo', balance, SALT, proof) is False


def with_sibling(i, s_hash=None, s_sum=None, side=None):
    """PROOF with sibling i changed."""
    h, s, sd = PROOF[i]
    out = list(PROOF)
    out[i] = (h if s_hash is None else s_hash, s if s_sum is None else s_sum, sd if side is None else side)
    return out


def swap_sums(a, b):
    out = list(PROOF)
    (ha, sa, da), (hb, sb, db) = out[a], out[b]
    out[a], out[b] = (ha, sb, da), (hb, sa, db)
    return out


check('honest proof still verifies', lambda: verify(ROOT_HASH, ROOT_SUM, 'dayo', BALANCE, SALT, PROOF))
check('sibling sums swapped between level 0 and level 2: fails', lambda: rejected(swap_sums(0, 2)))
check('sibling sum of -100: returns False', lambda: rejected(with_sibling(0, s_sum=-100)))
check('top sibling sum lowered by 1,000,000 kobo: fails', lambda: rejected(with_sibling(2, s_sum=PROOF[2][1] - 1_000_000)))
check('one byte of a sibling hash changed: fails',
      lambda: rejected(with_sibling(1, s_hash=bytes([PROOF[1][0][0] ^ 1]) + PROOF[1][0][1:])))
check('a 31-byte sibling hash: returns False', lambda: rejected(with_sibling(1, s_hash=PROOF[1][0][:31])))
check("side 'X': returns False", lambda: rejected(with_sibling(0, side='X')))
check('proof one sibling short: fails', lambda: rejected(PROOF[:-1]))
check('proof with an extra zero sibling: fails', lambda: rejected(PROOF + [(bytes(32), 0, 'R')]))
check("balance sent as the text '4500': returns False", lambda: rejected(balance='4500'))
check('balance sent as True: returns False', lambda: rejected(balance=True))

print(f'\n{passed}/{checks} passed')
