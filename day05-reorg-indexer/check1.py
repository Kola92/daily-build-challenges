"""Step 1 check: a straight chain, no reorgs yet. Credits at exactly N confirmations, once."""
from chain import GENESIS_PARENT, build_chain, deposit, make_block
from reorg_indexer import CONFIRMED, PENDING, Indexer

results = []


def check(label, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail else ""))


USDC = 1_000_000  # 1 USDC in its smallest unit
chain = build_chain(1, GENESIS_PARENT, 20, {
    3: [deposit("0xaa", "alice", 500 * USDC)],
    5: [deposit("0xbb", "bob", 20 * USDC, idx=0), deposit("0xbb", "carol", 30 * USDC, idx=1)],
})

ix = Indexer(confirmations=12)
for b in chain[:13]:                      # head = #13, so block #3 has 13 - 3 + 1 = 11 confirmations
    ix.on_block(b)
rec = ix.deposits[("0xaa", 0)]
check("at 11 confirmations alice's deposit is PENDING and nothing is credited",
      rec["status"] == PENDING and ix.ledger == {}, f"status {rec['status']}, ledger {ix.ledger}")

ix.on_block(chain[13])                    # head = #14: block #3 now has 12 confirmations
check("at exactly 12 confirmations it's CONFIRMED and credited",
      rec["status"] == CONFIRMED and ix.ledger.get("alice") == 500 * USDC, f"ledger {ix.ledger}")

for b in chain:                           # the whole feed, including blocks already seen
    ix.on_block(b)
for b in chain:                           # and all of it again
    ix.on_block(b)
check("feeding every block twice credits alice once", ix.ledger.get("alice") == 500 * USDC, f"alice {ix.ledger.get('alice')}")
check("two deposits in one transaction (idx 0 and 1) are two records, both credited",
      ix.ledger.get("bob") == 20 * USDC and ix.ledger.get("carol") == 30 * USDC, f"ledger {ix.ledger}")

fast = Indexer(confirmations=1)
fast.on_block(chain[0]); fast.on_block(chain[1]); fast.on_block(chain[2])
check("with N=1 a deposit is credited in the block that contains it", fast.ledger.get("alice") == 500 * USDC)

stranger = make_block(21, "0xnotourblock", [])
try:
    ix.on_block(stranger)
    check("a block that doesn't extend our chain is refused for now", False, "it was accepted")
except NotImplementedError:
    check("a block that doesn't extend our chain is refused for now (step 2 handles it)", True)

print(f"\n{sum(results)}/{len(results)} checks passed")
