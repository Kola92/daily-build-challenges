"""Step 2 check: reorgs below the confirmation depth, both ways they show up."""
from chain import GENESIS_PARENT, FakeNode, build_chain, deposit
from reorg_indexer import CONFIRMED, PENDING, REVERTED, Indexer

results = []


def records_for(ix, account):
    """Every deposit record for one customer, however the indexer keys them."""
    return [r for r in ix.deposits.values() if r["account"] == account]


def check(label, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail else ""))


USDC = 1_000_000
# Main chain #1-#10. Bob's deposit is in #9, Carol's in #10.
main = build_chain(1, GENESIS_PARENT, 10, {
    9: [deposit("0xbb", "bob", 100 * USDC)],
    10: [deposit("0xcc", "carol", 70 * USDC)],
})
# A rival branch splits off after #8 and wins: #9', #10', ... #24'.
# Bob's transaction is included again, one block later, in #10'. Carol's isn't.
alt = build_chain(9, main[7]["hash"], 16, {10: [deposit("0xbb", "bob", 100 * USDC)]}, salt="B")
node = FakeNode(main, alt)

print("Case 1: a block arrives at a height we already hold, with a different hash")
ix = Indexer(confirmations=12, get_block=node.get_block)
for b in main:
    ix.on_block(b)
for b in alt[:3]:                         # #9', #10', #11'
    ix.on_block(b)
bobs, carols = records_for(ix, "bob"), records_for(ix, "carol")
bob, carol = bobs[0], carols[0]
check("one reorg, 2 blocks orphaned (#9 and #10)", ix.reorgs == [(2, 9)], f"reorgs {ix.reorgs}")
check("our #9 and #10 are now the new branch's blocks",
      ix.hash_at(9) == alt[0]["hash"] and ix.hash_at(10) == alt[1]["hash"] and ix.head == 11)
check("bob's deposit is still ONE record, PENDING, now pointing at #10'",
      len(bobs) == 1 and bob["status"] == PENDING
      and bob["block_hash"] == alt[1]["hash"], f"{bob}")
check("carol's deposit wasn't included again, so it's REVERTED", carol["status"] == REVERTED, carol["status"])
check("nothing credited yet: both were too young", ix.ledger == {}, f"ledger {ix.ledger}")

for b in alt[3:]:                         # keep building on the new branch, up to #24'
    ix.on_block(b)
check("once #10' has 12 confirmations, bob is credited exactly once",
      bob["status"] == CONFIRMED and ix.ledger == {"bob": 100 * USDC}, f"ledger {ix.ledger}")
check("carol is never credited", "carol" not in ix.ledger)

print("\nCase 2: the new head's parent doesn't match, and blocks in between are missing")
ix2 = Indexer(confirmations=12, get_block=node.get_block)
for b in main:
    ix2.on_block(b)
ix2.on_block(alt[4])                      # straight to #13': we never saw #9'-#12'
check("walked back through the node to the fork point and switched branches",
      ix2.reorgs == [(2, 13)] and ix2.hash_at(9) == alt[0]["hash"] and ix2.head == 13, f"reorgs {ix2.reorgs}")
check("same outcome for the deposits: bob moved to #10', carol REVERTED",
      records_for(ix2, "bob")[0]["block_hash"] == alt[1]["hash"] and records_for(ix2, "carol")[0]["status"] == REVERTED)

print("\nReplaying the whole feed")
before = dict(ix.ledger)
for b in main + alt:
    ix.on_block(b)
check("replaying every block again changes nothing (no new reorg, same ledger)",
      ix.ledger == before and len(ix.reorgs) == 1, f"ledger {ix.ledger}, reorgs {ix.reorgs}")

print(f"\n{sum(results)}/{len(results)} checks passed")
