"""Step 3 check: a reorg deep enough to undo a credit is refused, and changes nothing."""
import copy

from chain import GENESIS_PARENT, FakeNode, build_chain, deposit
from reorg_indexer import Indexer, ReorgBeyondConfirmationDepth

results = []


def check(label, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail else ""))


USDC = 1_000_000
# Alice's deposit is in #3. Main chain runs to #14, so #3 has exactly 12 confirmations: credited.
main = build_chain(1, GENESIS_PARENT, 14, {3: [deposit("0xaa", "alice", 500 * USDC)]})


def fresh(node):
    ix = Indexer(confirmations=12, get_block=node.get_block)
    for b in main:
        ix.on_block(b)
    return ix


print("A rival branch from #2 replaces #3-#14: 12 blocks, including Alice's credited one")
deep = build_chain(3, main[1]["hash"], 13, salt="B")       # #3' ... #15'
node = FakeNode(main, deep)
ix = fresh(node)
check("alice was credited first", ix.ledger == {"alice": 500 * USDC})
snapshot = copy.deepcopy((ix.canonical, ix.deposits, ix.ledger))
try:
    ix.on_block(deep[0])
    check("a 12-block reorg is refused", False, f"accepted; ledger {ix.ledger}, alice {ix.deposits[('0xaa', 0)]['status']}")
except ReorgBeyondConfirmationDepth as e:
    check("a 12-block reorg is refused", True, str(e))
check("after the refusal nothing changed: same chain, same deposits, same ledger",
      snapshot == (ix.canonical, ix.deposits, ix.ledger))

print("\nSame deep fork, but only its tip arrives (#15')")
calls = []
node2 = FakeNode(main, deep)
ix2 = Indexer(confirmations=12, get_block=lambda h: calls.append(h) or node2.get_block(h))
for b in main:
    ix2.on_block(b)
try:
    ix2.on_block(deep[-1])
    check("the deep fork is refused when walking back too", False, "accepted")
except ReorgBeyondConfirmationDepth:
    check("the deep fork is refused when walking back too", True)
check("it stopped asking the node once the fork was too deep (no more than 12 lookups)",
      len(calls) <= 12, f"{len(calls)} lookups")

print("\nOne block shallower: a rival branch from #3 replaces #4-#14 (11 blocks)")
ok_fork = build_chain(4, main[2]["hash"], 12, salt="C")    # #4' ... #15'
ix3 = fresh(FakeNode(main, ok_fork))
try:
    for b in ok_fork:
        ix3.on_block(b)
    check("an 11-block reorg is allowed, because alice's block #3 isn't touched",
          ix3.reorgs and ix3.reorgs[0][0] == 11 and ix3.ledger == {"alice": 500 * USDC}, f"reorgs {ix3.reorgs}")
except ReorgBeyondConfirmationDepth as e:
    check("an 11-block reorg is allowed", False, str(e))

print("\nAfter a refusal, the indexer keeps working")
ix.on_block(build_chain(15, main[-1]["hash"], 1)[0])
check("the next block on our own chain is accepted", ix.head == 15)

print(f"\n{sum(results)}/{len(results)} checks passed")
