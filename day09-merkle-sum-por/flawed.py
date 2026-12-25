"""Stretch: the flawed sum tree, and the cheat it allows.

In the flawed version a parent's hash commits only to l_sum + r_sum, not to each
child's sum. A cheating exchange uses that to hide the whole smaller half of its
books at the top of the tree, and every customer's proof still checks out.
The fixed version (por.parent) catches it.

Run: python flawed.py
"""
import random

from por import NODE, build, enc_sum, h, load_csv, parent, prove, verify


def parent_flawed(left, right):
    """THE BUG: the hash locks in the total, not how it splits between the two children."""
    (l_hash, l_sum), (r_hash, r_sum) = left, right
    return h(NODE, enc_sum(l_sum + r_sum), l_hash, r_hash), l_sum + r_sum


def build_with(combine, accounts, rng):
    """por.build's honest leaves and salts, with the levels above rebuilt by `combine`."""
    tree = build(accounts, rng)
    level = tree.levels[0]
    levels = [level]
    while len(level) > 1:
        level = [combine(level[i], level[i + 1]) for i in range(0, len(level), 2)]
        levels.append(level)
    tree.levels = levels
    return tree


def cheat(tree, combine):
    """Publish total = the bigger half, instead of both halves added together.

    Customers in the left half are told the right half is smaller than it is,
    and the other way round, so both groups add up to the same fake total."""
    left, right = tree.levels[-2]                    # the two halves under the root
    fake_total = max(left[1], right[1])
    told_left = (right[0], fake_total - left[1])     # what left customers see of the right half
    told_right = (left[0], fake_total - right[1])    # what right customers see of the left half
    fake_root = combine(left, told_left)             # the root the exchange publishes

    half = len(tree.levels[0]) // 2
    proofs = {}
    for user_id, pos in tree.index.items():
        salt, balance, proof = prove(tree, user_id)  # honest below the top
        s_hash, s_sum = told_left if pos < half else told_right
        proof[-1] = (s_hash, s_sum, proof[-1][2])    # doctor only the top sibling
        proofs[user_id] = (salt, balance, proof)
    return fake_root, proofs


def run(combine, accounts):
    """Returns (real total, published total, customers whose proof verifies, customers)."""
    tree = build_with(combine, accounts, random.Random(1))
    fake_root, proofs = cheat(tree, combine)
    passed = [u for u, (salt, balance, proof) in proofs.items()
              if verify(*fake_root, u, balance, salt, proof, combine=combine)]
    return tree.root[1], fake_root[1], passed, list(proofs)


if __name__ == '__main__':
    accounts = load_csv('accounts.csv')
    for name, combine in (('FLAWED', parent_flawed), ('FIXED ', parent)):
        real, published, passed, everyone = run(combine, accounts)
        failed = [u for u in everyone if u not in passed]
        print(f'{name}  real {real}  published {published}  hidden {real - published} kobo  '
              f'proofs that verify {len(passed)}/{len(everyone)}  caught by: {", ".join(failed) or "nobody"}')
