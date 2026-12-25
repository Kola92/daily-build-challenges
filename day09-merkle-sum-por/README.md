# Day 09: Merkle sum tree for proof of liabilities

How an exchange or custody desk proves it counts every customer's balance, without showing anyone else's. Python standard library only.

## How it works

- **Leaf** = SHA-256(0x00, salt, user_id, balance), carrying that balance. A random 32-byte salt per customer stops anyone guessing a balance from a hash.
- **Parent** = SHA-256(0x01, left_sum, left_hash, right_sum, right_hash), carrying left_sum + right_sum. Each child's sum is locked into the hash on its own.
- **Root:** its sum is total liabilities. That hash and total get published.
- **Proof:** a customer gets the neighbour (hash, sum, side) at each level. They rebuild up to the root and check they land on the published hash **and** total.

## Rules it enforces

- Balances are whole minor units (kobo), never floats. Negative, duplicate, decimal and empty IDs are refused.
- Odd levels are padded with zero-balance dummy leaves, never by copying a node (CVE-2012-2459). A copy would count that balance twice.
- 0x00 / 0x01 prefixes, so a parent can never pass as a leaf.
- `verify` rejects any negative sibling sum, and returns False on bad input instead of crashing.
- 0 accounts: total 0, nobody to prove. 1 account: the leaf is the root, and the proof is empty.

## Files

| File | What it does |
|------|--------------|
| `por.py` | `build`, `prove`, `verify`, `load_csv` |
| `accounts.csv` | 7 fictional KolaBank customers, balances in kobo |
| `check1.py` to `check3.py` | Build, prove/verify, and 11 attacks on a proof |
| `test_por.py` | 10 unittest tests for the acceptance criteria |
| `flawed.py`, `test_flawed.py` | Stretch: the flawed tree and the cheat it allows |

## Run it

```bash
python por.py
python -m unittest -v
python flawed.py
```

## Stretch: why each sum must be hashed on its own

The flawed version hashes only `l_sum + r_sum`. That locks in the total, not the split. A cheating exchange publishes the bigger half as the total, and tells each half that the other half is smaller than it is:

```
FLAWED  real 424254574  published 325000024  hidden 99254550 kobo  proofs that verify 7/7  caught by: nobody
FIXED   real 424254574  published 325000024  hidden 99254550 kobo  proofs that verify 4/7  caught by: emeka, funke, gbenga
```

With the flawed tree, ₦992,545.50 of liabilities disappears and every customer's proof still checks out. With the fixed tree, the same cheat breaks 3 customers' proofs.

## What a proof of reserves still doesn't prove

The root total only covers liabilities in the tree. It doesn't prove the exchange owns the coins (they could be borrowed for the snapshot), that another exchange isn't showing the same coins, that debts outside the tree are covered, or that it stays true after the snapshot.
