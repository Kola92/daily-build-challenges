"""The drop's acceptance tests. Run with: python -m pytest -q"""
import pytest

from chain import GENESIS_PARENT, FakeNode, build_chain, deposit
from reorg_indexer import CONFIRMED, PENDING, REVERTED, Indexer, ReorgBeyondConfirmationDepth

USDC = 1_000_000


def feed_all(ix, blocks):
    for b in blocks:
        ix.on_block(b)


def expected_ledger(ix, n):
    """Work out the right answer independently: walk OUR final chain and add up
    every deposit whose block has at least n confirmations, each (tx, idx) once."""
    totals, counted = {}, set()
    for number, block in ix.canonical.items():
        if ix.head - number + 1 < n:
            continue
        for d in block["deposits"]:
            if (d["tx_hash"], d["idx"]) not in counted:
                counted.add((d["tx_hash"], d["idx"]))
                totals[d["account"]] = totals.get(d["account"], 0) + d["amount"]
    return totals


# ---- the three cases the drop names -------------------------------------------

def test_straight_chain_credits_at_depth_n():
    chain = build_chain(1, GENESIS_PARENT, 14, {3: [deposit("0xaa", "alice", 500 * USDC)]})
    ix = Indexer(confirmations=12)
    feed_all(ix, chain[:13])
    assert ix.deposits[("0xaa", 0)]["status"] == PENDING and ix.ledger == {}   # 11 confirmations
    ix.on_block(chain[13])
    assert ix.deposits[("0xaa", 0)]["status"] == CONFIRMED                       # 12 confirmations
    assert ix.ledger == {"alice": 500 * USDC}


def test_two_block_reorg_below_n_no_credit_no_duplicate():
    main = build_chain(1, GENESIS_PARENT, 10, {9: [deposit("0xbb", "bob", 100 * USDC)]})
    alt = build_chain(9, main[7]["hash"], 3, {10: [deposit("0xbb", "bob", 100 * USDC)]}, salt="B")
    ix = Indexer(confirmations=12, get_block=FakeNode(main, alt).get_block)
    feed_all(ix, main + alt)
    assert ix.reorgs == [(2, 9)]
    assert list(ix.deposits) == [("0xbb", 0)]                  # one record, not two
    assert ix.deposits[("0xbb", 0)]["block_hash"] == alt[1]["hash"]
    assert ix.ledger == {}                                     # too young to credit


def test_reorg_deeper_than_n_raises_and_changes_nothing():
    main = build_chain(1, GENESIS_PARENT, 14, {3: [deposit("0xaa", "alice", 500 * USDC)]})
    deep = build_chain(3, main[1]["hash"], 13, salt="B")
    ix = Indexer(confirmations=12, get_block=FakeNode(main, deep).get_block)
    feed_all(ix, main)
    with pytest.raises(ReorgBeyondConfirmationDepth):
        ix.on_block(deep[0])
    assert ix.ledger == {"alice": 500 * USDC}
    assert ix.deposits[("0xaa", 0)]["status"] == CONFIRMED


# ---- a messy feed: two reorgs, a dropped tx, a re-included tx, a batch -----------

def messy_feed():
    deps = {
        2: [deposit("0x01", "alice", 50 * USDC)],
        5: [deposit("0x02", "bob", 20 * USDC, idx=0), deposit("0x02", "carol", 30 * USDC, idx=1)],
        9: [deposit("0x03", "dan", 7 * USDC)],
        10: [deposit("0x04", "eve", 9 * USDC)],
    }
    main = build_chain(1, GENESIS_PARENT, 10, deps)
    # First reorg after #8: dan's tx comes back in #10', eve's is dropped.
    alt1 = build_chain(9, main[7]["hash"], 8, {10: [deposit("0x03", "dan", 7 * USDC)]}, salt="B")   # #9'-#16'
    # Second reorg after #14': a new deposit for frank lands in #16''.
    alt2 = build_chain(15, alt1[5]["hash"], 20, {16: [deposit("0x05", "frank", 4 * USDC)]}, salt="C")  # #15''-#34''
    return main + alt1 + alt2, FakeNode(main, alt1, alt2)


@pytest.mark.parametrize("n", [3, 6, 12])
def test_ledger_equals_canonical_deposits_at_depth_n(n):
    blocks, node = messy_feed()
    ix = Indexer(confirmations=n, get_block=node.get_block)
    feed_all(ix, blocks)
    assert len(ix.reorgs) == 2
    assert ix.ledger == expected_ledger(ix, n)
    assert ix.deposits[("0x04", 0)]["status"] == REVERTED       # eve's tx never came back


def test_replaying_the_whole_feed_twice_changes_nothing():
    blocks, node = messy_feed()
    ix = Indexer(confirmations=12, get_block=node.get_block)
    feed_all(ix, blocks)
    first = (dict(ix.ledger), {k: dict(v) for k, v in ix.deposits.items()}, len(ix.reorgs))
    feed_all(ix, blocks)
    assert (dict(ix.ledger), {k: dict(v) for k, v in ix.deposits.items()}, len(ix.reorgs)) == first


def test_with_n_of_1_every_reorg_is_too_deep():
    # Crediting at 1 confirmation means even a 1-block reorg could undo money,
    # so the indexer refuses it. This is the "credit after 1 confirmation" bank from the drop.
    blocks, node = messy_feed()
    ix = Indexer(confirmations=1, get_block=node.get_block)
    with pytest.raises(ReorgBeyondConfirmationDepth):
        feed_all(ix, blocks)
