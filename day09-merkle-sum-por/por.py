"""Merkle sum tree for proof of liabilities.

Every customer balance goes into a leaf. Every parent carries a hash AND a sum.
The root's sum is the total the exchange owes. Amounts are integer minor units
(kobo, satoshis), never floats.
"""
import csv
import hashlib
import secrets
import sys
from dataclasses import dataclass

LEAF = b'\x00'   # domain prefix for leaves
NODE = b'\x01'   # domain prefix for parents, so a parent can't pass as a leaf
SUM_BYTES = 16   # sums are written as 16-byte numbers: no total is ever too big


def h(*parts):
    return hashlib.sha256(b''.join(parts)).digest()


def enc_sum(amount):
    """An amount as fixed-width bytes. Negative amounts are refused."""
    if amount < 0:
        raise ValueError(f'negative amount: {amount}')
    return amount.to_bytes(SUM_BYTES, 'big')


def enc_id(user_id):
    """Length first, then the ID, so 'ab' + 'c' can never read the same as 'a' + 'bc'."""
    raw = user_id.encode('utf-8')
    return len(raw).to_bytes(2, 'big') + raw


def leaf(salt, user_id, balance):
    """(hash, sum) for one customer. The salt stops anyone guessing a balance from the hash."""
    return h(LEAF, salt, enc_id(user_id), enc_sum(balance)), balance


def parent(left, right):
    """(hash, sum) for a parent. Each child's sum goes into the hash on its own."""
    (l_hash, l_sum), (r_hash, r_sum) = left, right
    return h(NODE, enc_sum(l_sum), l_hash, enc_sum(r_sum), r_hash), l_sum + r_sum


def pad(nodes, make_dummy):
    """Grow the leaf list to a power of two with zero-balance dummy leaves.
    Never copy a real node: a copy would count that balance twice."""
    size = 1
    while size < len(nodes):
        size *= 2
    return nodes + [make_dummy() for _ in range(size - len(nodes))]


@dataclass
class Tree:
    levels: list    # levels[0] = leaves, levels[-1] = [root]
    index: dict     # user_id -> leaf position
    salts: dict     # user_id -> salt
    balances: dict  # user_id -> balance

    @property
    def root(self):
        return self.levels[-1][0]


def build(accounts, rng=None):
    """accounts: list of (user_id, balance_minor).
    rng: a random.Random for repeatable tests. None = real randomness (secrets).
    0 accounts: one dummy leaf, root sum 0, nobody to prove."""
    new_salt = (lambda: rng.randbytes(32)) if rng else (lambda: secrets.token_bytes(32))
    leaves, index, salts, balances = [], {}, {}, {}
    for user_id, balance in accounts:
        if not user_id:
            raise ValueError('empty user_id')
        if user_id in index:
            raise ValueError(f'duplicate user_id: {user_id}')
        if type(balance) is not int:
            raise ValueError(f'{user_id}: balance must be a whole number of minor units, got {balance!r}')
        if balance < 0:
            raise ValueError(f'{user_id}: negative balance {balance}')
        salt = new_salt()
        index[user_id], salts[user_id], balances[user_id] = len(leaves), salt, balance
        leaves.append(leaf(salt, user_id, balance))

    level = pad(leaves, lambda: leaf(new_salt(), '', 0))
    levels = [level]
    while len(level) > 1:
        level = [parent(level[i], level[i + 1]) for i in range(0, len(level), 2)]
        levels.append(level)
    return Tree(levels, index, salts, balances)


def load_csv(path):
    """user_id,balance_minor rows. int('12.50') raises, so a decimal amount is refused."""
    with open(path, newline='', encoding='utf-8') as f:
        return [(row['user_id'].strip(), int(row['balance_minor'])) for row in csv.DictReader(f)]


def prove(tree, user_id):
    """What one customer needs to check their own balance: salt, balance, and the
    sibling (hash, sum, side) at each level, bottom up. side 'L' = the sibling sits on the left."""
    if user_id not in tree.index:
        raise KeyError(f'unknown user_id: {user_id}')
    pos = tree.index[user_id]
    path = []
    for level in tree.levels[:-1]:
        sibling = pos ^ 1                      # flip the last bit: 4 <-> 5, 2 <-> 3
        s_hash, s_sum = level[sibling]
        path.append((s_hash, s_sum, 'L' if sibling < pos else 'R'))
        pos //= 2                              # the parent's position on the next level up
    return tree.salts[user_id], tree.balances[user_id], path


def verify(root_hash, root_sum, user_id, balance, salt, proof, combine=None):
    """Rebuild from the customer's leaf up to the root.
    True only if BOTH the hash and the total match what was published."""
    try:
        if type(balance) is not int or balance < 0:
            return False
        node = leaf(salt, user_id, balance)
        for s_hash, s_sum, side in proof:
            if type(s_sum) is not int or s_sum < 0 or len(s_hash) != 32:
                return False                   # a negative sibling would hide money
            if side == 'L':
                node = (combine or parent)((s_hash, s_sum), node)
            elif side == 'R':
                node = (combine or parent)(node, (s_hash, s_sum))
            else:
                return False
    except (ValueError, TypeError):
        return False
    return node == (root_hash, root_sum)


if __name__ == '__main__':
    accounts = load_csv(sys.argv[1] if len(sys.argv) > 1 else 'accounts.csv')
    tree = build(accounts)
    root_hash, root_sum = tree.root
    print(f'accounts: {len(accounts)}   leaves after padding: {len(tree.levels[0])}   levels: {len(tree.levels)}')
    print(f'root hash: {root_hash.hex()}')
    print(f'root sum:  {root_sum} kobo  (total liabilities)')

    salt, balance, proof = prove(tree, 'dayo')
    print(f'\ndayo checks balance {balance} with {len(proof)} siblings:')
    for s_hash, s_sum, side in proof:
        print(f'  {side}  sum {s_sum:>11}  hash {s_hash.hex()[:16]}...')
    print('dayo verifies:', verify(root_hash, root_sum, 'dayo', balance, salt, proof))
